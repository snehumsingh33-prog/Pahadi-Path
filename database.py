import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DEFAULT_DATABASE_FILE = ROOT / "pahadipath.db"

STARTER_TRAILS = (
    {
        "id": "nag-tibba",
        "name": "Nag Tibba",
        "region": "Pantwari · Garhwal",
        "difficulty": "Easy",
        "duration": "2 days",
        "distanceKm": 16,
        "altitudeM": 3022,
        "season": "Oct – Apr",
        "summary": "A welcoming first summit with forest paths and wide views of the Bandarpoonch range.",
        "description": "A popular weekend route from Pantwari that climbs through oak and rhododendron forest to the Nag Tibba summit. The trail is a rewarding introduction to Himalayan trekking, with broad mountain views on clear days.",
        "image": "https://images.unsplash.com/photo-1464822759023-fed622ff2c3b?auto=format&fit=crop&w=1000&q=82",
        "imageAlt": "Snow-dusted Himalayan peaks above a green valley",
    },
    {
        "id": "dayara-bugyal",
        "name": "Dayara Bugyal",
        "region": "Raithal · Uttarkashi",
        "difficulty": "Moderate",
        "duration": "4 days",
        "distanceKm": 22,
        "altitudeM": 3639,
        "season": "May – Jun · Sep – Nov",
        "summary": "Open alpine meadows, gentle ridgelines, and a new view around every bend.",
        "description": "Dayara Bugyal is known for its expansive high-altitude meadows and sweeping views of the Gangotri range. The approach from Raithal passes through forest before opening onto the bugyal.",
        "image": "https://images.unsplash.com/photo-1470770841072-f978cf4d019e?auto=format&fit=crop&w=1000&q=82",
        "imageAlt": "A quiet mountain lake surrounded by green alpine slopes",
    },
    {
        "id": "kedarkantha",
        "name": "Kedarkantha",
        "region": "Sankri · Uttarkashi",
        "difficulty": "Moderate",
        "duration": "5 days",
        "distanceKm": 20,
        "altitudeM": 3810,
        "season": "Dec – Apr · May",
        "summary": "A forest-to-summit journey with a big Himalayan skyline at the top.",
        "description": "Starting near Sankri, this well-known trail winds through pine forest and open camps toward a rounded summit.",
        "image": "https://images.unsplash.com/photo-1486870591958-9b9d0d1dda99?auto=format&fit=crop&w=1000&q=82",
        "imageAlt": "A mountain trail winding toward a snowy summit",
    },
    {
        "id": "valley-of-flowers",
        "name": "Valley of Flowers",
        "region": "Govindghat · Chamoli",
        "difficulty": "Moderate",
        "duration": "3 days",
        "distanceKm": 18,
        "altitudeM": 3658,
        "season": "Jul – Sep",
        "summary": "A monsoon-season walk through a UNESCO-listed landscape in full bloom.",
        "description": "This high-altitude valley is celebrated for its seasonal alpine flowers and dramatic setting in the Nanda Devi Biosphere Reserve.",
        "image": "https://images.unsplash.com/photo-1470252649378-9c29740c9fa8?auto=format&fit=crop&w=1000&q=82",
        "imageAlt": "Soft morning light falling over a flower-filled mountain meadow",
    },
    {
        "id": "chopta-chandrashila",
        "name": "Chopta – Chandrashila",
        "region": "Chopta · Rudraprayag",
        "difficulty": "Easy",
        "duration": "2 days",
        "distanceKm": 8,
        "altitudeM": 4000,
        "season": "Apr – Jun · Sep – Nov",
        "summary": "A short, steep climb rewarded with an almost 360-degree Himalayan panorama.",
        "description": "From Chopta, the route climbs past Tungnath before continuing to the Chandrashila summit.",
        "image": "https://images.unsplash.com/photo-1464278533981-50106e6176b1?auto=format&fit=crop&w=1000&q=82",
        "imageAlt": "Sunrise over layered mountain ridges",
    },
    {
        "id": "har-ki-dun",
        "name": "Har Ki Dun",
        "region": "Sankri · Uttarkashi",
        "difficulty": "Challenging",
        "duration": "7 days",
        "distanceKm": 54,
        "altitudeM": 3566,
        "season": "Apr – Jun · Sep – Nov",
        "summary": "A longer valley walk through old villages, river bends, and deep mountain country.",
        "description": "Har Ki Dun follows the Supin valley through remote settlements and forested mountain terrain.",
        "image": "https://images.unsplash.com/photo-1500530855697-b586d89ba3ee?auto=format&fit=crop&w=1000&q=82",
        "imageAlt": "A mountain valley with a winding path through green slopes",
    },
)

TRAIL_FIELDS = (
    "id",
    "name",
    "region",
    "difficulty",
    "duration",
    "distanceKm",
    "altitudeM",
    "season",
    "summary",
    "description",
    "image",
    "imageAlt",
)


class TrailDatabase:
    def __init__(self, database_file=DEFAULT_DATABASE_FILE):
        self.database_file = Path(database_file)
        self.database_file.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.database_file)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self._create_tables()
        initialized = self.connection.execute(
            "SELECT value FROM app_state WHERE key = 'seeded'"
        ).fetchone()
        if initialized is None:
            if self.connection.execute("SELECT COUNT(*) FROM trails").fetchone()[0] == 0:
                self.reset_trails()
            else:
                with self.connection:
                    self.connection.execute(
                        "INSERT INTO app_state (key, value) VALUES ('seeded', '1')"
                    )

    def _create_tables(self):
        with self.connection:
            self.connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS trails (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    region TEXT NOT NULL,
                    difficulty TEXT NOT NULL CHECK (difficulty IN ('Easy', 'Moderate', 'Challenging')),
                    duration TEXT NOT NULL,
                    distance_km REAL NOT NULL CHECK (distance_km > 0),
                    altitude_m INTEGER NOT NULL CHECK (altitude_m >= 0),
                    season TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    description TEXT NOT NULL,
                    image TEXT NOT NULL,
                    image_alt TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS saved_trails (
                    trail_id TEXT PRIMARY KEY REFERENCES trails(id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS app_state (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _to_dict(row):
        return {
            "id": row["id"],
            "name": row["name"],
            "region": row["region"],
            "difficulty": row["difficulty"],
            "duration": row["duration"],
            "distanceKm": row["distance_km"],
            "altitudeM": row["altitude_m"],
            "season": row["season"],
            "summary": row["summary"],
            "description": row["description"],
            "image": row["image"],
            "imageAlt": row["image_alt"],
        }

    @staticmethod
    def _values(trail):
        missing = [field for field in TRAIL_FIELDS if field not in trail]
        if missing:
            raise ValueError(f"Missing trail fields: {', '.join(missing)}")
        return (
            trail["id"],
            trail["name"],
            trail["region"],
            trail["difficulty"],
            trail["duration"],
            trail["distanceKm"],
            trail["altitudeM"],
            trail["season"],
            trail["summary"],
            trail["description"],
            trail["image"],
            trail["imageAlt"],
        )

    def list_trails(self, search="", difficulty="All", saved_only=False, sort="recommended"):
        conditions = []
        parameters = []
        if search.strip():
            conditions.append(
                "(name || ' ' || region || ' ' || summary || ' ' || season) LIKE ? COLLATE NOCASE"
            )
            parameters.append(f"%{search.strip()}%")
        if difficulty != "All":
            conditions.append("difficulty = ?")
            parameters.append(difficulty)
        if saved_only:
            conditions.append("id IN (SELECT trail_id FROM saved_trails)")

        order_by = {
            "shortest": "distance_km ASC, name COLLATE NOCASE",
            "longest": "distance_km DESC, name COLLATE NOCASE",
            "altitude": "altitude_m DESC, name COLLATE NOCASE",
        }.get(sort, "rowid")
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        rows = self.connection.execute(
            f"SELECT * FROM trails {where} ORDER BY {order_by}", parameters
        ).fetchall()
        return [self._to_dict(row) for row in rows]

    def get_trail(self, trail_id):
        row = self.connection.execute(
            "SELECT * FROM trails WHERE id = ?", (trail_id,)
        ).fetchone()
        return self._to_dict(row) if row else None

    def saved_ids(self):
        rows = self.connection.execute(
            "SELECT trail_id FROM saved_trails ORDER BY trail_id"
        ).fetchall()
        return {row["trail_id"] for row in rows}

    def toggle_saved(self, trail_id):
        if not self.get_trail(trail_id):
            raise ValueError("The selected trail no longer exists.")
        with self.connection:
            existing = self.connection.execute(
                "SELECT 1 FROM saved_trails WHERE trail_id = ?", (trail_id,)
            ).fetchone()
            if existing:
                self.connection.execute(
                    "DELETE FROM saved_trails WHERE trail_id = ?", (trail_id,)
                )
                return False
            self.connection.execute(
                "INSERT INTO saved_trails (trail_id) VALUES (?)", (trail_id,)
            )
            return True

    def save_trail(self, trail):
        with self.connection:
            self.connection.execute(
                """
                INSERT INTO trails (
                    id, name, region, difficulty, duration, distance_km, altitude_m,
                    season, summary, description, image, image_alt
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    region = excluded.region,
                    difficulty = excluded.difficulty,
                    duration = excluded.duration,
                    distance_km = excluded.distance_km,
                    altitude_m = excluded.altitude_m,
                    season = excluded.season,
                    summary = excluded.summary,
                    description = excluded.description,
                    image = excluded.image,
                    image_alt = excluded.image_alt
                """,
                self._values(trail),
            )

    def delete_trail(self, trail_id):
        with self.connection:
            cursor = self.connection.execute(
                "DELETE FROM trails WHERE id = ?", (trail_id,)
            )
            return cursor.rowcount > 0

    def reset_trails(self):
        with self.connection:
            self.connection.execute("DELETE FROM trails")
            self.connection.executemany(
                """
                INSERT INTO trails (
                    id, name, region, difficulty, duration, distance_km, altitude_m,
                    season, summary, description, image, image_alt
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [self._values(trail) for trail in STARTER_TRAILS],
            )
            self.connection.execute(
                """
                INSERT INTO app_state (key, value) VALUES ('seeded', '1')
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """
            )

    def close(self):
        self.connection.close()
