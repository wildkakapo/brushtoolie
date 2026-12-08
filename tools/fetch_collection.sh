#!/bin/sh
# Refresh the list of mods in the server's Steam Workshop collection.
# Usage: tools/fetch_collection.sh [COLLECTION_ID]
set -e
ID="${1:-3476386799}"
DIR="$(cd "$(dirname "$0")/.." && pwd)/data/collection"
mkdir -p "$DIR"
API=https://api.steampowered.com/ISteamRemoteStorage

curl -sf -X POST "$API/GetCollectionDetails/v1/" \
  -d collectioncount=1 -d "publishedfileids[0]=$ID" -o "$DIR/coll.json"

QUERY=$(python3 -I -c '
import json, sys
c = json.load(open(sys.argv[1]))["response"]["collectiondetails"][0]["children"]
ids = [x["publishedfileid"] for x in c]
print("itemcount=%d" % len(ids) + "".join("&publishedfileids[%d]=%s" % (i, x) for i, x in enumerate(ids)))
' "$DIR/coll.json")

curl -sf -X POST "$API/GetPublishedFileDetails/v1/" --data "$QUERY" -o "$DIR/details.json"
echo "Collection $ID: $(python3 -I -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["response"]["collectiondetails"][0]["children"]))' "$DIR/coll.json") items"
