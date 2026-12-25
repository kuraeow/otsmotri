"""Combine overlapping sets for display without treating visual similarity as identity."""
def combine(groups):
    parent = {}
    def root(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for group in groups:
        ids = [f['id'] for f in group['files']]
        for i in ids:
            parent.setdefault(i, i)
            parent[root(i)] = root(ids[0])
    parts = {}
    for g in groups:
        parts.setdefault(root(g['files'][0]['id']), []).append(g)
    result = []
    for rows in parts.values():
        if len(rows) == 1:
            result.append(rows[0])
            continue
        files = {f['id']:f for row in rows for f in row['files']}
        sets = [sorted(f['id'] for f in row['files']) for row in rows if row['exact']]
        previous = [[row['exact'],sorted(f['id'] for f in row['files'])] for row in rows]
        result.append(dict(exact=False, date=min(r['date'] for r in rows),
                           files=sorted(files.values(),key=lambda f:(not f['locked'],f['owner'],f['id'])),
                           exactSets=sets, previous=previous))
    return result


def check_content(group, targets, remain, action, path, digest):
    if not remain:
        raise ValueError('Нельзя убрать последнюю доступную копию.')
    path(remain[0])
    sets = [[f['id'] for f in group['files']]] if group['exact'] else group.get('exactSets', [])
    selected = [f for f in group['files'] if f['id'] in targets]
    if action == 'quick' and any(not any(f['id'] in s for s in sets) for f in selected):
        raise ValueError('Для быстрой очистки нужны точные копии.')
    for identical in sets:
        removed = [f for f in selected if f['id'] in identical]
        if not removed:
            continue
        same = [f for f in remain if f['id'] in identical]
        if action == 'quick':
            same = [f for f in same if f['locked'] and f['path'].startswith('/example/media/Camera/')]
            if not same or any(f['locked'] for f in removed):
                raise ValueError('Для быстрой очистки нужна точная копия в Camera.')
        if not same:
            if action != 'review' or not any(f['locked'] for f in remain):
                raise ValueError('Оставьте хотя бы одну побайтно идентичную копию.')
            path(next(f for f in remain if f['locked']))
            continue
        expected = digest(path(same[0]))
        if any(digest(path(f)) != expected for f in removed):
            raise ValueError('Содержимое копий изменилось.')
