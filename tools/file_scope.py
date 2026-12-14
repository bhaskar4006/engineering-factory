"""Compare already validated repository-relative file declarations. No Git or filesystem reads."""


def related_paths(paths):
    """Index equal file names and declared file/directory replacements.

    If 'app' is a file on one branch, 'app/test' cannot coexist with it.
    Siblings such as 'app/test' and 'app/help' do not conflict with each other.
    """
    by_name = {path.casefold(): [] for path in paths}
    for path in by_name:
        # A project session declares the whole checkout with one root marker.
        if "." in by_name and path != ".":
            by_name["."].append(path)
            by_name[path].append(".")
        parent = path
        while "/" in parent:
            parent = parent.rsplit("/", 1)[0]
            if parent in by_name:
                by_name[path].append(parent)
                by_name[parent].append(path)
    return {path: (path, *sorted(others)) for path, others in by_name.items()}


def collisions(tasks):
    """Yield pairs of (task, access, path) in declaration order."""
    entries = [(key, kind, path) for key, task in tasks for kind in ("writes", "reads")
               for path in task[kind]]
    related = related_paths(path for _, _, path in entries)
    seen = {}
    for entry in entries:
        key, kind, path = entry
        name = path.casefold()
        for other in related[name]:
            for prior in seen.get(other, ()):
                if name == other and key != prior[0] and kind == prior[1] == "reads":
                    continue
                yield prior, entry
        seen.setdefault(name, []).append(entry)
