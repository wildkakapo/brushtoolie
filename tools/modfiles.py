"""Locate the Build 42 .pack/.tiles files for every mod in the server's workshop collection."""
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKSHOP = os.path.expanduser("~/Library/Application Support/Steam/steamapps/workshop/content/108600")


def _version_key(d):
    nums = re.findall(r"\d+", os.path.basename(d))
    return tuple(int(n) for n in nums)


def _active_dirs(mod_dir):
    """B42 loads common/ plus the highest 42.x version folder (version folder wins).
    Mods without either are B41-only layouts; fall back to the mod root."""
    versions = [d for d in glob.glob(os.path.join(mod_dir, "42*")) if os.path.isdir(d)]
    common = os.path.join(mod_dir, "common")
    dirs = []
    if os.path.isdir(common):
        dirs.append(common)
    if versions:
        dirs.append(max(versions, key=_version_key))
    if not dirs:
        dirs.append(mod_dir)
    return dirs


def _collect(dirs, rel_glob):
    files = {}
    for d in dirs:  # later dirs override earlier ones for the same relative path
        for p in glob.glob(os.path.join(d, rel_glob)):
            files[os.path.relpath(p, d)] = p
    return [files[k] for k in sorted(files)]


def collection_mods():
    coll = json.load(open(os.path.join(ROOT, "data", "collection", "coll.json")))
    details = json.load(open(os.path.join(ROOT, "data", "collection", "details.json")))
    titles = {d["publishedfileid"]: d.get("title", "") for d in details["response"]["publishedfiledetails"]}
    for child in coll["response"]["collectiondetails"][0]["children"]:
        wid = child["publishedfileid"]
        base = os.path.join(WORKSHOP, wid, "mods")
        if not os.path.isdir(base):
            continue
        for mod_dir in sorted(glob.glob(os.path.join(base, "*"))):
            if not os.path.isdir(mod_dir):
                continue
            dirs = _active_dirs(mod_dir)
            packs = _collect(dirs, "media/texturepacks/*.pack")
            tiles = _collect(dirs, "media/*.tiles")
            if not packs and not tiles:
                continue
            yield dict(
                workshop_id=wid,
                title=titles.get(wid) or os.path.basename(mod_dir),
                mod_dir=os.path.basename(mod_dir),
                packs=packs,
                tiles=tiles,
            )
