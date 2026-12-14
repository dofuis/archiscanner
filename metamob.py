"""MetaMob quest reads and replayable absolute quantity updates."""
import re
import unicodedata

import requests

from model import CATALOG

BASE = "https://www.metamob.fr/api/v1"


def name_key(value):
    return unicodedata.normalize("NFC", value).replace("’", "'").strip().casefold()


def monster_name_key(value):
    normalized = unicodedata.normalize("NFD", name_key(value))
    return "".join(letter for letter in normalized if not unicodedata.combining(letter))


class MetaMob:
    def __init__(self, key):
        self.http = requests.Session()
        self.http.headers["Authorization"] = f"Bearer {key}"

    def request(self, path, *, params=None, body=None):
        response = self.http.request("PATCH" if body is not None else "GET",
                                     BASE + path, params=params, json=body, timeout=12)
        if not response.ok:
            raise ValueError(f"MetaMob HTTP {response.status_code}")
        return response.json()

    def quests(self):
        return self.request("/quests")["data"]

    @staticmethod
    def path(slug):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", slug):
            raise ValueError("Invalid MetaMob quest identifier.")
        return f"/quests/{slug}"

    def monsters(self, slug):
        path = self.path(slug) + "/monsters"
        offset = 0
        while True:
            page = self.request(path, params={"limit": 100, "offset": offset})
            data = page["data"]
            batch = data["monsters"] if isinstance(data, dict) else data
            yield from batch
            offset += len(batch)
            pagination = page.get("pagination") or (
                data.get("pagination", {}) if isinstance(data, dict) else {}
            )
            if not batch or (pagination and offset >= pagination["total"]):
                return
            if not pagination and len(batch) < 100:
                return

    def plan(self, slug, counts, parallel, mode):
        by_name = {}
        for row in self.monsters(slug):
            monster = row.get("monster", row)
            name = monster["name"]
            label = name.get("fr", "") if isinstance(name, dict) else name
            by_name.setdefault(monster_name_key(label), []).append((monster, row))
        changes, missing = [], []
        for key, quantity in counts.items():
            label = CATALOG[key]["name"]
            matches = by_name.get(monster_name_key(label), [])
            if len(matches) != 1:
                missing.append(label)
                continue
            monster, row = matches[0]
            current = row["quantity"]
            final = current + quantity if mode == "add" else quantity
            if final < 0:
                raise ValueError(f"{label}: {final} < 0 (MetaMob)")
            if final > 99:
                raise ValueError(f"{label}: {final} > 99 (MetaMob)")
            changes.append({"monster_id": monster["id"], "name": label,
                            "before": current, "scanned": quantity,
                            "kind": CATALOG[key]["kind"], "quantity": final})
        return {"slug": slug, "parallel": parallel, "changes": changes, "missing": missing}

    def apply(self, plan):
        path = self.path(plan["slug"])
        rows = [{"monster_id": row["monster_id"], "quantity": row["quantity"]}
                for row in plan["changes"]]
        for start in range(0, len(rows), 200):
            self.request(path + "/monsters", body={"monsters": rows[start:start + 200]})
