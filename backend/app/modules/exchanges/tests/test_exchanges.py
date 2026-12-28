"""Database integration tests for exchanges (E1-E4)."""

from sqlalchemy import text


def test_propose_accept_closes_competing_and_both_confirm_completes(
    client, db, as_user, make_user, make_listing
):
    owner = make_user("Hana")
    p1_user = make_user("Abebe")
    p2_user = make_user("Dawit")

    target = make_listing(owner, title="Casio FX-991ES")
    offer1 = make_listing(p1_user, title="Calculus Book")
    offer2 = make_listing(p2_user, title="Desk Lamp")
    non_exchange = make_listing(p1_user, title="Sale Item", listing_type="sale")

    # Self-proposal and non-exchange offered item rejected
    assert (
        client.post(
            "/api/v1/exchanges",
            headers=as_user(owner),
            json={"target_listing_id": target, "offered_listing_ids": [target]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/exchanges",
            headers=as_user(p1_user),
            json={"target_listing_id": target, "offered_listing_ids": [non_exchange]},
        ).status_code
        == 422
    )

    p1 = client.post(
        "/api/v1/exchanges",
        headers=as_user(p1_user),
        json={
            "target_listing_id": target,
            "offered_listing_ids": [offer1],
            "message": "Swap for calculus book?",
        },
    )
    assert p1.status_code == 201
    p1_id = p1.json()["id"]
    assert p1.json()["my_role"] == "proposer"

    p2 = client.post(
        "/api/v1/exchanges",
        headers=as_user(p2_user),
        json={"target_listing_id": target, "offered_listing_ids": [offer2]},
    )
    assert p2.status_code == 201
    p2_id = p2.json()["id"]

    # Owner lists received proposals
    received = client.get("/api/v1/exchanges?box=received", headers=as_user(owner))
    assert received.status_code == 200
    assert received.json()["total"] == 2

    # Owner accepts p1 -> target + offer1 reserved, p2 closed
    acc = client.post(f"/api/v1/exchanges/{p1_id}/accept", headers=as_user(owner))
    assert acc.status_code == 200
    assert acc.json()["status"] == "accepted"

    p2_after = client.get(f"/api/v1/exchanges/{p2_id}", headers=as_user(p2_user))
    assert p2_after.json()["status"] == "closed"

    # Both parties confirm -> completed, listings unavailable (exchanged)
    c1 = client.post(f"/api/v1/exchanges/{p1_id}/confirm", headers=as_user(owner))
    assert c1.json()["status"] == "accepted"
    assert c1.json()["owner_confirmed"] is True

    c2 = client.post(f"/api/v1/exchanges/{p1_id}/confirm", headers=as_user(p1_user))
    assert c2.json()["status"] == "completed"
    assert c2.json()["proposer_confirmed"] is True

    statuses = dict(
        db.execute(
            text("SELECT id, status FROM listings WHERE id IN (:t, :o1, :o2)"),
            {"t": target, "o1": offer1, "o2": offer2},
        ).all()
    )
    assert statuses == {
        target: "unavailable",
        offer1: "unavailable",
        offer2: "available",
    }


def test_accept_then_cancel_releases_listings_and_withdraw_reject(
    client, db, as_user, make_user, make_listing
):
    owner = make_user("Owner")
    proposer = make_user("Proposer")
    target = make_listing(owner, title="Target")
    offered = make_listing(proposer, title="Offered")

    prop = client.post(
        "/api/v1/exchanges",
        headers=as_user(proposer),
        json={"target_listing_id": target, "offered_listing_ids": [offered]},
    ).json()

    assert (
        client.post(
            f"/api/v1/exchanges/{prop['id']}/accept", headers=as_user(owner)
        ).status_code
        == 200
    )
    cancelled = client.post(
        f"/api/v1/exchanges/{prop['id']}/cancel", headers=as_user(proposer)
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    statuses = dict(
        db.execute(
            text("SELECT id, status FROM listings WHERE id IN (:t, :o)"),
            {"t": target, "o": offered},
        ).all()
    )
    assert statuses == {target: "available", offered: "available"}

    # New proposal can be withdrawn by proposer
    prop2 = client.post(
        "/api/v1/exchanges",
        headers=as_user(proposer),
        json={"target_listing_id": target, "offered_listing_ids": [offered]},
    ).json()
    wd = client.post(
        f"/api/v1/exchanges/{prop2['id']}/withdraw", headers=as_user(proposer)
    )
    assert wd.status_code == 200
    assert wd.json()["status"] == "withdrawn"
