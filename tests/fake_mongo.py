"""A tiny in-memory stand-in for the pymongo features CampusFlow uses (tests only)."""
import copy


def _get(doc, key):
    return doc.get(key)


def _match_value(actual, cond):
    if isinstance(cond, dict) and any(k.startswith("$") for k in cond):
        for op, val in cond.items():
            if op == "$in":
                if actual not in val:
                    return False
            elif op == "$nin":
                if actual in val:
                    return False
            elif op == "$ne":
                if actual == val:
                    return False
            elif op == "$gt":
                if actual is None or not actual > val:
                    return False
            elif op == "$gte":
                if actual is None or not actual >= val:
                    return False
            elif op == "$lt":
                if actual is None or not actual < val:
                    return False
            elif op == "$lte":
                if actual is None or not actual <= val:
                    return False
            elif op == "$exists":
                if (actual is not None) != val:
                    return False
            else:
                raise NotImplementedError(op)
        return True
    return actual == cond


def matches(doc, flt):
    for key, cond in (flt or {}).items():
        if key == "$or":
            if not any(matches(doc, f) for f in cond):
                return False
        elif key == "$and":
            if not all(matches(doc, f) for f in cond):
                return False
        elif not _match_value(_get(doc, key), cond):
            return False
    return True


class Cursor:
    def __init__(self, docs):
        self.docs = docs

    def sort(self, key, direction=1):
        keys = key if isinstance(key, list) else [(key, direction)]
        for k, d in reversed(keys):
            self.docs.sort(key=lambda x, k=k: (x.get(k) is None, x.get(k)), reverse=(d == -1))
        return self

    def limit(self, n):
        self.docs = self.docs[:n]
        return self

    def __iter__(self):
        return iter(copy.deepcopy(self.docs))


class Collection:
    def __init__(self):
        self.docs = []

    def create_index(self, *a, **k):
        return "idx"

    def insert_one(self, doc):
        if "_id" not in doc:
            raise ValueError("fake db needs _id")
        if any(d["_id"] == doc["_id"] for d in self.docs):
            raise Exception("duplicate key")
        self.docs.append(copy.deepcopy(doc))

    def insert_many(self, docs):
        for d in docs:
            self.insert_one(d)

    def find(self, flt=None, projection=None):
        return Cursor([d for d in self.docs if matches(d, flt)])

    def find_one(self, flt=None):
        for d in self.docs:
            if matches(d, flt):
                return copy.deepcopy(d)
        return None

    def count_documents(self, flt):
        return sum(1 for d in self.docs if matches(d, flt))

    def _apply(self, doc, update):
        for op, fields in update.items():
            if op == "$set":
                doc.update(copy.deepcopy(fields))
            elif op == "$inc":
                for k, v in fields.items():
                    doc[k] = doc.get(k, 0) + v
            elif op == "$push":
                for k, v in fields.items():
                    doc.setdefault(k, []).append(copy.deepcopy(v))
            elif op == "$unset":
                for k in fields:
                    doc.pop(k, None)
            elif op == "$setOnInsert":
                pass
            else:
                raise NotImplementedError(op)

    def update_one(self, flt, update, upsert=False):
        for d in self.docs:
            if matches(d, flt):
                self._apply(d, update)
                return
        if upsert:
            doc = {k: v for k, v in flt.items() if not k.startswith("$") and not isinstance(v, dict)}
            doc.update(copy.deepcopy(update.get("$setOnInsert", {})))
            self._apply(doc, update)
            self.docs.append(doc)

    def update_many(self, flt, update):
        for d in self.docs:
            if matches(d, flt):
                self._apply(d, update)

    def delete_one(self, flt):
        for i, d in enumerate(self.docs):
            if matches(d, flt):
                del self.docs[i]
                return

    def delete_many(self, flt):
        self.docs = [d for d in self.docs if not matches(d, flt)]


class FakeDB:
    def __init__(self):
        self._cols = {}

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self._cols.setdefault(name, Collection())

    def __getitem__(self, name):
        return getattr(self, name)