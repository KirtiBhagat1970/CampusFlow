
"""A tiny in-memory stand-in for the pymongo features CampusFlow uses (tests only)."""

import copy


# Get a value from a document using its key
def _get(doc, key):
    return doc.get(key)


# Check whether a value matches the given MongoDB condition
def _match_value(actual, cond):
    if isinstance(cond, dict) and any(k.startswith("$") for k in cond):
        for op, val in cond.items():

            # Check if value exists in the given list
            if op == "$in":
                if actual not in val:
                    return False

            # Check if value does not exist in the list
            elif op == "$nin":
                if actual in val:
                    return False

            # Check if value is not equal
            elif op == "$ne":
                if actual == val:
                    return False

            # Comparison operators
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

            # Check whether a field exists
            elif op == "$exists":
                if (actual is not None) != val:
                    return False
            else:
                raise NotImplementedError(op)

        return True

    return actual == cond


# Match a document with the given filter conditions
def matches(doc, flt):
    for key, cond in (flt or {}).items():

        # Match at least one condition
        if key == "$or":
            if not any(matches(doc, f) for f in cond):
                return False

        # Match all conditions
        elif key == "$and":
            if not all(matches(doc, f) for f in cond):
                return False

        # Match a normal field condition
        elif not _match_value(_get(doc, key), cond):
            return False

    return True


# Cursor class handles sorting, limiting and iteration
class Cursor:
    def __init__(self, docs):
        self.docs = docs

    # Sort documents in ascending or descending order
    def sort(self, key, direction=1):
        keys = key if isinstance(key, list) else [(key, direction)]
        for k, d in reversed(keys):
            self.docs.sort(
                key=lambda x, k=k: (x.get(k) is None, x.get(k)),
                reverse=(d == -1)
            )
        return self

    # Return only the requested number of documents
    def limit(self, n):
        self.docs = self.docs[:n]
        return self

    # Allow iteration over copied documents
    def __iter__(self):
        return iter(copy.deepcopy(self.docs))


# Collection class simulates a MongoDB collection
class Collection:
    def __init__(self):
        self.docs = []

    # Create a dummy index for testing
    def create_index(self, *a, **k):
        return "idx"

    # Insert a single document
    def insert_one(self, doc):
        if "_id" not in doc:
            raise ValueError("fake db needs _id")
        if any(d["_id"] == doc["_id"] for d in self.docs):
            raise Exception("duplicate key")
        self.docs.append(copy.deepcopy(doc))

    # Insert multiple documents
    def insert_many(self, docs):
        for d in docs:
            self.insert_one(d)

    # Find documents matching the filter
    def find(self, flt=None, projection=None):
        return Cursor([d for d in self.docs if matches(d, flt)])

    # Find the first matching document
    def find_one(self, flt=None):
        for d in self.docs:
            if matches(d, flt):
                return copy.deepcopy(d)
        return None

    # Count matching documents
    def count_documents(self, flt):
        return sum(1 for d in self.docs if matches(d, flt))

    # Apply update operations to a document
    def _apply(self, doc, update):
        for op, fields in update.items():

            # Set or replace field values
            if op == "$set":
                doc.update(copy.deepcopy(fields))

            # Increase numeric field values
            elif op == "$inc":
                for k, v in fields.items():
                    doc[k] = doc.get(k, 0) + v

            # Add an item to an array
            elif op == "$push":
                for k, v in fields.items():
                    doc.setdefault(k, []).append(copy.deepcopy(v))

            # Remove specified fields
            elif op == "$unset":
                for k in fields:
                    doc.pop(k, None)

            # Set only during insertion
            elif op == "$setOnInsert":
                pass
            else:
                raise NotImplementedError(op)

    # Update the first matching document
    def update_one(self, flt, update, upsert=False):
        for d in self.docs:
            if matches(d, flt):
                self._apply(d, update)
                return

        # Insert a new document if upsert is enabled
        if upsert:
            doc = {
                k: v for k, v in flt.items()
                if not k.startswith("$") and not isinstance(v, dict)
            }
            doc.update(copy.deepcopy(update.get("$setOnInsert", {})))
            self._apply(doc, update)
            self.docs.append(doc)

    # Update all matching documents
    def update_many(self, flt, update):
        for d in self.docs:
            if matches(d, flt):
                self._apply(d, update)

    # Delete the first matching document
    def delete_one(self, flt):
        for i, d in enumerate(self.docs):
            if matches(d, flt):
                del self.docs[i]
                return

    # Delete all matching documents
    def delete_many(self, flt):
        self.docs = [d for d in self.docs if not matches(d, flt)]


# FakeDB class manages multiple in-memory collections
class FakeDB:
    def __init__(self):
        self._cols = {}

    # Access collections using dot notation
    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return self._cols.setdefault(name, Collection())

    # Access collections using dictionary notation
    def __getitem__(self, name):
        return getattr(self, name)
