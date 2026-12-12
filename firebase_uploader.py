"""Upload a JSON array of documents to a Firestore collection.

    python firebase_uploader.py Most_Wickets_Innings.json            # collection = file name
    python firebase_uploader.py data.json --collection My_Collection --replace
"""
import argparse
import json
import sys
from pathlib import Path

import settings
from actions.firestore_client import get_db

BATCH = 400  # Firestore limit is 500 writes per batch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("json_file", type=Path)
    parser.add_argument("--collection", help="target collection (default: file name without extension)")
    parser.add_argument("--replace", action="store_true", help="delete existing documents first")
    args = parser.parse_args()

    try:
        data = json.loads(args.json_file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print("cannot read %s: %s" % (args.json_file, exc), file=sys.stderr)
        return 1
    if not isinstance(data, list) or not all(isinstance(d, dict) for d in data):
        print("JSON must be a list of objects", file=sys.stderr)
        return 1

    db = get_db()
    ref = db.collection(args.collection or args.json_file.stem)
    if args.replace:
        for doc in ref.stream():
            doc.reference.delete()
    for start in range(0, len(data), BATCH):
        batch = db.batch()
        for doc in data[start:start + BATCH]:
            batch.set(ref.document(), doc)
        batch.commit()
    print("uploaded %d documents to %s" % (len(data), ref.id))
    return 0


if __name__ == "__main__":
    sys.exit(main())
