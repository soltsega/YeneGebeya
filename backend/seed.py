"""Idempotent starter seed data for YeneGebeya.

Seeds all 20 areas, 7 categories, demo community users, at least 10 listings
in every category (70+ total), a generated JPEG image + thumbnail for every
listing, plus sample interests, conversations, exchange proposals, and posts.

Run from ``backend/``:
    python seed.py
"""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import text

from app.core import storage
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.modules.exchanges.schemas import ProposalCreate
from app.modules.exchanges.service import create_proposal
from app.modules.giveaways.service import express_interest
from app.modules.messaging.service import notify, open_conversation, send_message
from app.modules.social.service import (
    add_listing_comment,
    add_post_comment,
    create_post,
)

AREAS = [
    "Addis Ketema",
    "Akaki Kality",
    "Arada",
    "Bole",
    "Gulele",
    "Kirkos",
    "Kolfe Keraniyo",
    "Lemi Kura",
    "Lideta",
    "Nifas Silk-Lafto",
    "Yeka",
    "Sidist Kilo",
    "6 Kilo",
    "5 Kilo",
    "4 Kilo",
    "Sefereselam",
    "Tikur Ambessa",
    "Commerce",
    "Yared School of Music",
    "FBE",
]

CATEGORIES = [
    "Books",
    "Electronics",
    "Clothing",
    "Shoes",
    "Beauty and Personal Care",
    "Appliances",
    "Other",
]

CATEGORY_PALETTES = {
    "Books": ((227, 236, 248), (49, 91, 152)),
    "Electronics": ((226, 232, 240), (30, 58, 138)),
    "Clothing": ((221, 241, 234), (11, 95, 79)),
    "Shoes": ((255, 239, 208), (146, 64, 14)),
    "Beauty and Personal Care": ((252, 231, 243), (157, 23, 77)),
    "Appliances": ((243, 232, 255), (107, 33, 168)),
    "Other": ((245, 240, 230), (180, 65, 31)),
}


def _render_listing_images(
    title: str, category: str, listing_type: str
) -> tuple[str, str]:
    (
        """Generate a clean product placeholder JPEG and thumbnail, """
        """return (file_path, thumb_path)."""
    )
    bg, accent = CATEGORY_PALETTES.get(category, ((245, 240, 230), (180, 65, 31)))
    img = Image.new("RGB", (800, 600), color=bg)
    draw = ImageDraw.Draw(img)

    # Decorative card frame and accent banner
    draw.rounded_rectangle(
        [(36, 36), (764, 564)], radius=28, fill=(255, 255, 255), outline=accent, width=4
    )
    draw.rounded_rectangle([(64, 64), (736, 176)], radius=18, fill=bg)

    font_lg = ImageFont.load_default(size=32)
    font_md = ImageFont.load_default(size=24)
    font_sm = ImageFont.load_default(size=18)

    badge = f"{category.upper()}  •  {listing_type.upper()}"
    draw.text((88, 104), badge, fill=accent, font=font_sm)

    # Wrap title nicely across up to 3 lines
    words = title.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= 26:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)

    y = 240
    for line in lines[:3]:
        draw.text((88, y), line, fill=(27, 27, 31), font=font_lg)
        y += 48

    draw.text((88, 492), "YeneGebeya Community Marketplace", fill=accent, font=font_md)

    full_buf = BytesIO()
    img.save(full_buf, format="JPEG", quality=85, optimize=True)
    file_path = storage.save_bytes(full_buf.getvalue(), "listings", ".jpg")

    thumb = img.copy()
    thumb.thumbnail((400, 300), Image.Resampling.LANCZOS)
    thumb_buf = BytesIO()
    thumb.save(thumb_buf, format="JPEG", quality=75, optimize=True)
    thumb_path = storage.save_bytes(thumb_buf.getvalue(), "listings/thumbs", ".jpg")
    return file_path, thumb_path


def _ensure_user(
    db,
    *,
    full_name: str,
    display_name: str,
    email: str,
    pw_hash: str,
    area_id: int,
    bio: str,
    role: str = "user",
) -> int:
    existing = db.execute(
        text("SELECT id FROM users WHERE email = :email"),
        {"email": email},
    ).scalar_one_or_none()
    if existing is not None:
        return int(existing)
    return int(
        db.execute(
            text(
                """
                INSERT INTO users (
                    full_name, display_name, email, password_hash, area_id, bio,
                    role
                )
                VALUES (:full_name, :display_name, :email, :pw, :area, :bio, :role)
                RETURNING id
                """
            ),
            {
                "full_name": full_name,
                "display_name": display_name,
                "email": email,
                "pw": pw_hash,
                "area": area_id,
                "bio": bio,
                "role": role,
            },
        ).scalar_one()
    )


def _ensure_listing(
    db,
    *,
    owner_id: int,
    title: str,
    description: str,
    category_id: int,
    condition: str,
    listing_type: str,
    price: float | None,
    wanted_description: str | None,
    area_id: int,
) -> tuple[int, bool]:
    existing = db.execute(
        text("SELECT id FROM listings WHERE title = :title AND NOT removed LIMIT 1"),
        {"title": title},
    ).scalar_one_or_none()
    if existing is not None:
        return int(existing), False
    lid = db.execute(
        text(
            """
            INSERT INTO listings (owner_id, title, description, category_id,
                                  condition, type, price, wanted_description, area_id)
            VALUES (:owner, :title, :desc, :cat, :cond, :type, :price, :wanted, :area)
            RETURNING id
            """
        ),
        {
            "owner": owner_id,
            "title": title,
            "desc": description,
            "cat": category_id,
            "cond": condition,
            "type": listing_type,
            "price": price,
            "wanted": wanted_description,
            "area": area_id,
        },
    ).scalar_one()
    return int(lid), True


# 10 sample listings per category (70 total) covering sale, giveaway, and exchange.
SAMPLE_CATALOG: dict[
    str, list[tuple[str, str, str, str, float | None, str | None, str]]
] = {
    "Books": [
        (
            "Atomic Habits (Hardcover)",
            "Great condition, no highlights or torn pages.",
            "like_new",
            "sale",
            550,
            None,
            "6 Kilo",
        ),
        (
            "Clean Code by Robert Martin",
            "Paperback edition, clean pages and intact spine.",
            "good",
            "sale",
            780,
            None,
            "Bole",
        ),
        (
            "The Alchemist Paperback",
            "Lightly read once, great for weekend reading.",
            "like_new",
            "giveaway",
            None,
            None,
            "Arada",
        ),
        (
            "Fikir Eske Mekabir (Amharic)",
            "Classic novel in sturdy hardcover binding.",
            "good",
            "exchange",
            None,
            "Looking for other classic Amharic novels",
            "4 Kilo",
        ),
        (
            "Introduction to Algorithms",
            "Comprehensive reference copy with clean margins.",
            "good",
            "sale",
            1450,
            None,
            "5 Kilo",
        ),
        (
            "Rich Dad Poor Dad",
            "Easy-to-read personal finance book, good condition.",
            "fair",
            "giveaway",
            None,
            None,
            "Kirkos",
        ),
        (
            "Deep Work by Cal Newport",
            "Minimal wear on cover, crisp interior pages.",
            "like_new",
            "sale",
            620,
            None,
            "Yeka",
        ),
        (
            "Ethiopian History Illustrated",
            "Well-preserved coffee table history book.",
            "like_new",
            "exchange",
            None,
            "Open to photography or art books",
            "Lideta",
        ),
        (
            "Sapiens: A Brief History",
            "Paperback copy, gently read once.",
            "good",
            "sale",
            690,
            None,
            "Nifas Silk-Lafto",
        ),
        (
            "English-Amharic Pocket Dictionary",
            "Handy compact dictionary for everyday use.",
            "good",
            "giveaway",
            None,
            None,
            "Commerce",
        ),
    ],
    "Electronics": [
        (
            "Samsung Galaxy A14 (64 GB)",
            "Unlocked phone in great working condition with original charger.",
            "good",
            "sale",
            9500,
            None,
            "Kirkos",
        ),
        (
            "USB-C Desk Lamp",
            "Adjustable warm LED desk lamp with three brightness levels.",
            "good",
            "giveaway",
            None,
            None,
            "Yeka",
        ),
        (
            "Logitech Wireless Mouse M185",
            "Smooth optical mouse with USB receiver and fresh battery.",
            "like_new",
            "sale",
            950,
            None,
            "Bole",
        ),
        (
            "JBL Tune 510BT Headphones",
            "Bluetooth on-ear headphones with strong battery life.",
            "like_new",
            "exchange",
            None,
            "Looking for a portable Bluetooth speaker",
            "Arada",
        ),
        (
            "Anker 10000mAh Power Bank",
            "Slim fast-charging power bank with USB-C input.",
            "good",
            "sale",
            1800,
            None,
            "Lideta",
        ),
        (
            "HDMI to HDMI Braided Cable (2m)",
            "Supports 4K display, barely used.",
            "new",
            "giveaway",
            None,
            None,
            "6 Kilo",
        ),
        (
            "Casio FX-991ES Plus Calculator",
            "Solar and battery scientific calculator, works great.",
            "like_new",
            "exchange",
            None,
            "Looking for a laptop stand or USB hub",
            "5 Kilo",
        ),
        (
            "TP-Link Wi-Fi Range Extender",
            "Compact wall-plug repeater for stronger signal.",
            "good",
            "sale",
            1350,
            None,
            "Lemi Kura",
        ),
        (
            "Phone Tripod with Remote",
            "Adjustable aluminum tripod for photos and video calls.",
            "like_new",
            "sale",
            850,
            None,
            "Yeka",
        ),
        (
            "4-Port USB 3.0 Hub",
            "Compact aluminum hub, works with Windows and Mac.",
            "good",
            "giveaway",
            None,
            None,
            "Gulele",
        ),
    ],
    "Clothing": [
        (
            "Winter jacket, size M",
            "Warm navy jacket, lightly used for one season.",
            "like_new",
            "giveaway",
            None,
            None,
            "Bole",
        ),
        (
            "Denim Jacket (Size L)",
            "Classic blue denim jacket, comfortable fit.",
            "good",
            "exchange",
            None,
            "Looking for fiction novels or indoor plants",
            "Nifas Silk-Lafto",
        ),
        (
            "Cotton Polo Shirt (Size M)",
            "Breathable olive green polo, worn twice.",
            "like_new",
            "sale",
            650,
            None,
            "Arada",
        ),
        (
            "Black Hoodie (Size L)",
            "Soft fleece-lined pullover hoodie.",
            "good",
            "sale",
            1100,
            None,
            "Yeka",
        ),
        (
            "Traditional Cotton Scarf (Netela)",
            "Handwoven white cotton scarf with subtle border.",
            "new",
            "sale",
            1400,
            None,
            "Gulele",
        ),
        (
            "Beige Chino Trousers (32W)",
            "Clean slim-straight chinos suitable for office or casual.",
            "like_new",
            "exchange",
            None,
            "Open to size L sweaters or casual shirts",
            "Kirkos",
        ),
        (
            "Raincoat Windbreaker (Size M)",
            "Lightweight packable jacket for rainy mornings.",
            "good",
            "giveaway",
            None,
            None,
            "Lideta",
        ),
        (
            "Knitted Cardigan (Size S)",
            "Warm cream cardigan, no pilling.",
            "like_new",
            "sale",
            900,
            None,
            "Bole",
        ),
        (
            "Sports Track Pants (Size M)",
            "Comfortable dark grey joggers with zip pockets.",
            "good",
            "sale",
            750,
            None,
            "Addis Ketema",
        ),
        (
            "Flannel Plaid Shirt (Size L)",
            "Red and black cotton flannel, soft fabric.",
            "good",
            "giveaway",
            None,
            None,
            "4 Kilo",
        ),
    ],
    "Shoes": [
        (
            "Nike Running Sneakers (Size 42)",
            "Clean black running shoes, worn a few times indoors.",
            "like_new",
            "exchange",
            None,
            "Looking for a durable laptop backpack or headphones",
            "Bole",
        ),
        (
            "Leather Oxford Shoes (Size 43)",
            "Polished brown formal shoes, worn to two events.",
            "like_new",
            "sale",
            3200,
            None,
            "Commerce",
        ),
        (
            "White Canvas Sneakers (Size 39)",
            "Washed and clean everyday low-top sneakers.",
            "good",
            "sale",
            1250,
            None,
            "Arada",
        ),
        (
            "Hiking Trail Boots (Size 44)",
            "Sturdy grip soles for weekend trails.",
            "good",
            "exchange",
            None,
            "Looking for camping gear or sports bag",
            "Yeka",
        ),
        (
            "Women's Flat Loafers (Size 38)",
            "Comfortable tan leatherette flats.",
            "like_new",
            "sale",
            1150,
            None,
            "Kirkos",
        ),
        (
            "Slip-On Sandals (Size 41)",
            "Lightweight rubber sandals, barely worn.",
            "good",
            "giveaway",
            None,
            None,
            "Akaki Kality",
        ),
        (
            "Adidas Training Shoes (Size 41)",
            "Breathable mesh upper, good cushioning.",
            "good",
            "sale",
            2400,
            None,
            "Lemi Kura",
        ),
        (
            "Black Ankle Boots (Size 39)",
            "Side-zip boots with low block heel.",
            "like_new",
            "sale",
            2100,
            None,
            "Bole",
        ),
        (
            "Kids Football Cleats (Size 36)",
            "Outgrown after one month, clean studs.",
            "like_new",
            "giveaway",
            None,
            None,
            "Kolfe Keraniyo",
        ),
        (
            "Suede Loafers (Size 42)",
            "Navy suede slip-ons, very comfortable.",
            "fair",
            "exchange",
            None,
            "Looking for casual size 42 sneakers",
            "Lideta",
        ),
    ],
    "Beauty and Personal Care": [
        (
            "Unopened Aloe Vera Skincare Gel",
            "Brand new 300ml soothing gel, bought an extra bottle.",
            "new",
            "giveaway",
            None,
            None,
            "Lideta",
        ),
        (
            "Ceramic Hair Straightener",
            "Heats evenly up to 220C, clean plates.",
            "like_new",
            "sale",
            1900,
            None,
            "Bole",
        ),
        (
            "Shea Butter Body Cream (250g)",
            "Sealed jar, rich natural moisturizer.",
            "new",
            "sale",
            520,
            None,
            "Yeka",
        ),
        (
            "Rechargeable Beard Trimmer",
            "Includes 4 guide combs and cleaning brush.",
            "like_new",
            "exchange",
            None,
            "Looking for cologne or skincare gift set",
            "Kirkos",
        ),
        (
            "Makeup Brush Set (12 Pieces)",
            "Unused synthetic bristles in travel pouch.",
            "new",
            "sale",
            780,
            None,
            "Arada",
        ),
        (
            "Vitamin C Facial Serum (30ml)",
            "Sealed box, expiry 2028.",
            "new",
            "sale",
            650,
            None,
            "Bole",
        ),
        (
            "Hair Dryer 1800W",
            "Two speed settings with concentrator nozzle.",
            "good",
            "sale",
            1450,
            None,
            "Nifas Silk-Lafto",
        ),
        (
            "Wooden Detangling Comb Set",
            "Wide-tooth and fine-tooth natural wood combs.",
            "new",
            "giveaway",
            None,
            None,
            "Gulele",
        ),
        (
            "Lavender Essential Oil (50ml)",
            "Sealed amber bottle for diffuser or bath.",
            "new",
            "exchange",
            None,
            "Open to scented candles or skincare items",
            "4 Kilo",
        ),
        (
            "Travel Toiletry Organizer",
            "Water-resistant hanging pouch, unused.",
            "new",
            "giveaway",
            None,
            None,
            "6 Kilo",
        ),
    ],
    "Appliances": [
        (
            "Electric Kettle 1.7L",
            "Stainless steel fast-boil kettle, works perfectly.",
            "good",
            "sale",
            1850,
            None,
            "Arada",
        ),
        (
            "Ceramic Coffee Set (6 Cups)",
            "Unused gift set with matching saucers in box.",
            "new",
            "sale",
            2400,
            None,
            "Bole",
        ),
        (
            "2-Slice Pop-Up Toaster",
            "Clean crumb tray, browns evenly.",
            "good",
            "sale",
            1600,
            None,
            "Yeka",
        ),
        (
            "Hand Blender Stick Mixer",
            "Great for soups and smoothies, stainless blade.",
            "like_new",
            "exchange",
            None,
            "Looking for a coffee grinder or toaster",
            "Kirkos",
        ),
        (
            "Steam Clothes Iron",
            "Non-stick soleplate, quick heat-up.",
            "good",
            "sale",
            1750,
            None,
            "Lideta",
        ),
        (
            "Tabletop Mini Fan",
            "Quiet 3-speed desk fan with tilt head.",
            "good",
            "giveaway",
            None,
            None,
            "Addis Ketema",
        ),
        (
            "2-Burner Electric Hot Plate",
            "Tested and working cleanly for compact kitchens.",
            "good",
            "sale",
            2900,
            None,
            "6 Kilo",
        ),
        (
            "French Press Coffee Maker (800ml)",
            "Borosilicate glass with extra mesh filter.",
            "like_new",
            "exchange",
            None,
            "Looking for ceramic mugs or tea kettle",
            "Bole",
        ),
        (
            "Sandwich Maker Grill",
            "Non-stick plates, easy wipe clean.",
            "fair",
            "giveaway",
            None,
            None,
            "Kolfe Keraniyo",
        ),
        (
            "Digital Kitchen Scale (5kg)",
            "Accurate gram/ounce readout with tare button.",
            "like_new",
            "sale",
            950,
            None,
            "Nifas Silk-Lafto",
        ),
    ],
    "Other": [
        (
            "Waterproof Laptop Backpack",
            "Fits up to 15.6-inch laptops with padded compartments.",
            "like_new",
            "exchange",
            None,
            "Open to size 42 sneakers or mechanical keyboard",
            "Yeka",
        ),
        (
            "Wooden Folding Study Table",
            "Compact folding table for home office or living room.",
            "fair",
            "sale",
            1600,
            None,
            "4 Kilo",
        ),
        (
            "Acoustic Guitar Bag (Padded)",
            "Fits standard dreadnought acoustic guitars.",
            "like_new",
            "sale",
            1300,
            None,
            "Yared School of Music",
        ),
        (
            "Yoga Mat (6mm Non-Slip)",
            "Clean purple mat with carrying strap.",
            "like_new",
            "sale",
            1100,
            None,
            "Bole",
        ),
        (
            "Set of 3 Ceramic Plant Pots",
            "Small indoor pots with drainage trays.",
            "new",
            "giveaway",
            None,
            None,
            "Gulele",
        ),
        (
            "Hard-Shell Carry-On Suitcase",
            "Smooth spinner wheels and working TSA lock.",
            "good",
            "exchange",
            None,
            "Looking for a large camping tent or office chair",
            "Kirkos",
        ),
        (
            "Wall-Mounted Key & Mail Rack",
            "Solid wood organizer with 5 brass hooks.",
            "new",
            "sale",
            700,
            None,
            "Arada",
        ),
        (
            "Stainless Steel Water Bottle (1L)",
            "Insulated flask, keeps drinks cold for 12 hours.",
            "like_new",
            "giveaway",
            None,
            None,
            "5 Kilo",
        ),
        (
            "Board Game: Chess & Checkers Set",
            "Folding wooden board with complete piece set.",
            "like_new",
            "exchange",
            None,
            "Looking for card games or puzzle sets",
            "Lideta",
        ),
        (
            "Desk Pen & Document Organizer",
            "Metal mesh tray with 4 compartments.",
            "good",
            "giveaway",
            None,
            None,
            "Commerce",
        ),
    ],
}


def seed() -> None:
    with SessionLocal() as db:
        for name in AREAS:
            db.execute(
                text(
                    "INSERT INTO areas (name) VALUES (:name) "
                    "ON CONFLICT (name) DO NOTHING"
                ),
                {"name": name},
            )
        for name in CATEGORIES:
            db.execute(
                text(
                    "INSERT INTO categories (name) VALUES (:name) "
                    "ON CONFLICT (name) DO NOTHING"
                ),
                {"name": name},
            )
        db.execute(
            text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
                "failed_login_window_start timestamptz"
            )
        )
        db.commit()

        area_ids = dict(db.execute(text("SELECT name::text, id FROM areas")).all())
        cat_ids = dict(db.execute(text("SELECT name::text, id FROM categories")).all())
        pw_hash = hash_password("Password1")

        abebe = _ensure_user(
            db,
            full_name="Abebe Kebede",
            display_name="Abebe K.",
            email="abebe@yenegebeya.local",
            pw_hash=pw_hash,
            area_id=area_ids["Yeka"],
            bio="Neighborhood seller and book collector in Yeka.",
        )
        hana = _ensure_user(
            db,
            full_name="Hana Mengistu",
            display_name="Hana M.",
            email="hana@yenegebeya.local",
            pw_hash=pw_hash,
            area_id=area_ids["Bole"],
            bio="Sharing gently used home items and clothes in Bole.",
        )
        dawit = _ensure_user(
            db,
            full_name="Dawit Tesfaye",
            display_name="Dawit T.",
            email="dawit@yenegebeya.local",
            pw_hash=pw_hash,
            area_id=area_ids["Kirkos"],
            bio="Tech enthusiast trading electronics and tools in Kirkos.",
        )
        selam = _ensure_user(
            db,
            full_name="Selamawit Bekele",
            display_name="Selam B.",
            email="selam@yenegebeya.local",
            pw_hash=pw_hash,
            area_id=area_ids["Arada"],
            bio="Home cook and reader around Arada.",
        )
        owners = [abebe, hana, dawit, selam]

        created_ids: dict[str, int] = {}
        idx = 0
        for cat_name, items in SAMPLE_CATALOG.items():
            for title, desc, cond, ltype, price, wanted, area_name in items:
                owner_id = owners[idx % len(owners)]
                if title == "Winter jacket, size M":
                    owner_id = hana
                elif title == "USB-C Desk Lamp":
                    owner_id = abebe
                elif title == "Nike Running Sneakers (Size 42)":
                    owner_id = dawit
                elif title == "Waterproof Laptop Backpack":
                    owner_id = abebe

                lid, _ = _ensure_listing(
                    db,
                    owner_id=owner_id,
                    title=title,
                    description=desc,
                    category_id=cat_ids[cat_name],
                    condition=cond,
                    listing_type=ltype,
                    price=price,
                    wanted_description=wanted,
                    area_id=area_ids[area_name],
                )
                created_ids[title] = lid
                idx += 1

        # Ensure EVERY non-removed listing has at least one real generated image.
        listings_without_images = db.execute(
            text(
                """
                SELECT l.id, l.title, l.type, c.name AS category
                FROM listings l
                JOIN categories c ON c.id = l.category_id
                LEFT JOIN listing_images li ON li.listing_id = l.id
                WHERE NOT l.removed AND li.id IS NULL
                ORDER BY l.id
                """
            )
        ).all()

        for row in listings_without_images:
            file_path, thumb_path = _render_listing_images(
                row.title, row.category, row.type
            )
            db.execute(
                text(
                    """
                    INSERT INTO listing_images (
                        listing_id, file_path, thumb_path, position
                    )
                    VALUES (:lid, :file_path, :thumb_path, 1)
                    """
                ),
                {"lid": row.id, "file_path": file_path, "thumb_path": thumb_path},
            )

        # Seed sample giveaway interest, conversation, and comment if none exist yet.
        jacket = created_ids["Winter jacket, size M"]
        lamp = created_ids["USB-C Desk Lamp"]
        sneakers = created_ids["Nike Running Sneakers (Size 42)"]
        backpack = created_ids["Waterproof Laptop Backpack"]

        if (
            db.execute(text("SELECT COUNT(*) FROM giveaway_interests")).scalar_one()
            == 0
        ):
            express_interest(
                db,
                listing_id=jacket,
                user_id=dawit,
                note="I can pick it up near Bole tomorrow afternoon!",
            )
            express_interest(
                db,
                listing_id=lamp,
                user_id=hana,
                note="Would love this for my home desk.",
            )
            notify(
                db, user_id=hana, type="giveaway_interest", link=f"/listings/{jacket}"
            )
            notify(
                db, user_id=abebe, type="giveaway_interest", link=f"/listings/{lamp}"
            )

        if db.execute(text("SELECT COUNT(*) FROM conversations")).scalar_one() == 0:
            conv = open_conversation(db, user_id=abebe, listing_id=jacket)
            send_message(
                db,
                user_id=abebe,
                conversation_id=conv.id,
                body="Hi Hana! Is the winter jacket still available?",
            )
            send_message(
                db,
                user_id=hana,
                conversation_id=conv.id,
                body="Yes, still available! Happy to meet near Bole.",
            )

        if (
            db.execute(
                text("SELECT COUNT(*) FROM comments WHERE listing_id IS NOT NULL")
            ).scalar_one()
            == 0
        ):
            add_listing_comment(
                db,
                user_id=dawit,
                listing_id=jacket,
                body="What brand is the jacket?",
            )

        if (
            db.execute(text("SELECT COUNT(*) FROM exchange_proposals")).scalar_one()
            == 0
        ):
            create_proposal(
                db,
                proposer_id=abebe,
                payload=ProposalCreate(
                    target_listing_id=sneakers,
                    offered_listing_ids=[backpack],
                    message="Happy to swap my laptop backpack for your sneakers!",
                ),
            )

        post_specs = [
            (
                hana,
                "Welcome to YeneGebeya! Feel free to post items you want to sell, "
                "give away, or swap in your neighborhood.",
                selam,
                "Great to have a local place for giveaways and swaps!",
            ),
            (
                selam,
                "Tip: Always meet in a public place and inspect the item before "
                "handing over cash or swapping.",
                dawit,
                "100% agree — daytime meetups at busy spots work best.",
            ),
            (
                dawit,
                "Anyone in Addis looking to swap used fiction books or kitchen "
                "appliances this weekend?",
                abebe,
                "I have a few hardcover books I'd be happy to trade!",
            ),
        ]
        for author_id, body, commenter_id, reply in post_specs:
            exists = db.execute(
                text("SELECT id FROM posts WHERE body = :body LIMIT 1"),
                {"body": body},
            ).scalar_one_or_none()
            if exists is None:
                post = create_post(db, user_id=author_id, body=body)
                add_post_comment(db, user_id=commenter_id, post_id=post.id, body=reply)

        _ensure_user(
            db,
            full_name="YeneGebeya Admin",
            display_name="Admin",
            email="admin@yenegebeya.local",
            pw_hash=pw_hash,
            area_id=area_ids["Bole"],
            bio="Community safety and moderation.",
            role="admin",
        )

        if db.execute(text("SELECT COUNT(*) FROM reports")).scalar_one() == 0:
            db.execute(
                text(
                    """
                    INSERT INTO reports (
                        reporter_id, target_type, target_id, reason, details
                    )
                    VALUES (
                        :reporter_id, 'listing', :listing_id, 'other',
                        'Sample report for admin review queue'
                    )
                    """
                ),
                {"reporter_id": dawit, "listing_id": jacket},
            )

        db.commit()
        print(
            "Seed complete: ensured 10 samples per category and generated "
            f"{len(listings_without_images)} listing images."
        )


if __name__ == "__main__":
    seed()
