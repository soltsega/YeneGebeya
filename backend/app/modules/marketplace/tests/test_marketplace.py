"""Database integration tests for marketplace discovery (M1, M2)."""

from sqlalchemy import text


def test_browse_returns_available_active_newest_first(client, make_user, make_listing):
    active = make_user("Active Seller")
    suspended = make_user("Suspended Seller", status="suspended")

    first = make_listing(active, title="Older book")
    second = make_listing(active, title="Newer jacket", listing_type="giveaway")
    make_listing(active, title="Removed item", removed=True)
    make_listing(active, title="Reserved item", status="reserved")
    make_listing(active, title="Sold item", status="unavailable", closed_reason="sold")
    make_listing(suspended, title="Suspended owner item")

    resp = client.get("/api/v1/listings")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert body["page"] == 1
    assert body["page_size"] == 20
    assert [item["id"] for item in body["items"]] == [second, first]
    assert "email" not in str(body).lower()


def test_browse_search_and_combined_filters(
    client, make_user, make_listing, refs_data
):
    seller = make_user("Seller")
    book_give = make_listing(
        seller,
        title="Calculus I Notes",
        description="Complete handwritten notes.",
        listing_type="giveaway",
        category_id=refs_data.cat_books,
        condition="like_new",
        area_id=refs_data.area_b,
    )
    make_listing(
        seller,
        title="Calculus Textbook",
        description="Paid sale copy.",
        listing_type="sale",
        price=400,
        category_id=refs_data.cat_books,
        condition="good",
        area_id=refs_data.area_a,
    )
    make_listing(
        seller,
        title="USB Cable",
        description="Mentions calculus in description too.",
        listing_type="giveaway",
        category_id=refs_data.cat_tech,
        condition="like_new",
        area_id=refs_data.area_b,
    )

    resp = client.get(
        "/api/v1/listings",
        params={
            "q": "CALCULUS",
            "type": "giveaway",
            "category_id": refs_data.cat_books,
            "condition": "like_new",
            "area_id": refs_data.area_b,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == book_give


def test_browse_out_of_range_page_returns_page_one(client, make_user, make_listing):
    seller = make_user("Seller")
    listing_id = make_listing(seller, title="Only listing")

    resp = client.get("/api/v1/listings", params={"page": 99})
    assert resp.status_code == 200
    body = resp.json()
    assert body["page"] == 1
    assert body["total"] == 1
    assert body["items"][0]["id"] == listing_id


def test_get_listing_detail_guest_and_viewer_actions(
    client, db, as_user, make_user, make_listing
):
    owner = make_user("Hana M.")
    buyer = make_user("Abebe K.")
    listing_id = make_listing(
        owner,
        title="Winter jacket",
        listing_type="giveaway",
        thumb="jacket-thumb.jpg",
    )
    db.execute(
        text(
            "INSERT INTO giveaway_interests (listing_id, user_id, note) "
            "VALUES (:lid, :uid, 'Need this!')"
        ),
        {"lid": listing_id, "uid": buyer},
    )

    guest = client.get(f"/api/v1/listings/{listing_id}")
    assert guest.status_code == 200
    gbody = guest.json()
    assert gbody["interest_count"] == 1
    assert gbody["my_interest"] is None
    assert gbody["owner"]["display_name"] == "Hana M."
    assert gbody["images"][0]["thumb_url"].endswith("jacket-thumb.jpg")
    assert gbody["viewer_actions"]["can_message"] is False
    assert gbody["viewer_actions"]["can_express_interest"] is False

    signed_in = client.get(f"/api/v1/listings/{listing_id}", headers=as_user(buyer))
    assert signed_in.status_code == 200
    bbody = signed_in.json()
    assert bbody["my_interest"] == {"exists": True, "selected": False}
    assert bbody["viewer_actions"]["can_withdraw_interest"] is True
    assert bbody["viewer_actions"]["can_express_interest"] is False
    assert bbody["viewer_actions"]["can_message"] is True
    assert bbody["viewer_actions"]["can_edit"] is False

    as_owner = client.get(f"/api/v1/listings/{listing_id}", headers=as_user(owner))
    assert as_owner.status_code == 200
    obody = as_owner.json()
    assert obody["viewer_actions"]["can_edit"] is True
    assert obody["viewer_actions"]["can_message"] is False
    assert obody["viewer_actions"]["can_report"] is False


def test_removed_or_closed_listing_hidden_except_owner(
    client, as_user, make_user, make_listing
):
    owner = make_user("Owner")
    other = make_user("Other")
    removed_id = make_listing(owner, title="Gone item", removed=True)
    reserved_id = make_listing(owner, title="Reserved item", status="reserved")

    assert client.get(f"/api/v1/listings/{removed_id}").status_code == 404
    assert (
        client.get(
            f"/api/v1/listings/{reserved_id}", headers=as_user(other)
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/listings/{reserved_id}", headers=as_user(owner)
        ).status_code
        == 200
    )


def test_list_user_listings_only_available(client, make_user, make_listing):
    seller = make_user("Seller")
    available = make_listing(seller, title="Available item")
    make_listing(seller, title="Reserved item", status="reserved")
    make_listing(seller, title="Removed item", removed=True)

    resp = client.get(f"/api/v1/users/{seller}/listings")
    assert resp.status_code == 200
    assert [i["id"] for i in resp.json()["items"]] == [available]

    suspended = make_user("Suspended", status="suspended")
    assert client.get(f"/api/v1/users/{suspended}/listings").status_code == 404
    assert client.get("/api/v1/users/999999/listings").status_code == 404
