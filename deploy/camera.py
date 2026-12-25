"""Only move manually selected Camera files. Paths are taken from the server catalog."""
import os, stat, datetime, uuid
from pathlib import Path

ROOT = Path('/mnt/example-media/Camera')
BIN = ROOT.parent / '.photo-cleaner-trash'
PREFIX = Path('/example/media/Camera')

def original(f):
    rel = Path(f['path']).relative_to(PREFIX)
    if '..' in rel.parts or rel.name != f['name'] or not rel.parts:
        raise ValueError('Некорректный путь Camera.')
    return ROOT / rel

def stored(f):
    return BIN / str(uuid.UUID(f['entry'])) / original(f).name

def available(f):
    return stored(f).is_file()

def regular(p):
    s = p.lstat()
    if not stat.S_ISREG(s.st_mode) or p.resolve(strict=True) != p:
        raise ValueError('Недопустимый файл Camera.')
    return s

def prepare(f, restore, digest):
    if BIN.resolve(strict=True) != BIN or ROOT.resolve(strict=True) != ROOT:
        raise ValueError('Проверьте монтирование Camera.')
    target = original(f)
    if target.parent.resolve(strict=True) != target.parent:
        raise ValueError('Нельзя использовать ссылку вместо папки.')
    if restore:
        if os.path.lexists(target):
            raise ValueError('Исходное имя занято. Восстановление отменено.')
        if digest(stored(f)) != f['sha256']:
            raise ValueError('Содержимое файла в корзине изменилось.')
        return f
    if regular(target).st_size != f['size']:
        raise ValueError('Размер файла изменился.')
    return dict(f,nas=True,entry=str(uuid.uuid4()),sha256=digest(target),
                deleted=datetime.datetime.now(datetime.timezone.utc).isoformat())

def move(f,restore):
    src, dst = original(f),stored(f)
    if restore:
        src,dst=dst,src
    else:
        dst.parent.mkdir(mode=0o700)
        dst.parent.chmod(0o700)
    before=regular(src)
    if dst.parent.resolve(strict=True)!=dst.parent:
        raise ValueError('Проверьте целевой каталог.')
    # NFS does not support RENAME_NOREPLACE here. A hard link fails on collision.
    try:
        os.link(src,dst,follow_symlinks=False)
    except FileExistsError:
        raise ValueError('Имя занято. Файл не перезаписан.')
    linked=regular(dst)
    if not os.path.samestat(linked,before) or not os.path.samestat(regular(src),linked):
        raise ValueError('Перемещение прервано. Проверьте оба пути.')
    src.unlink()
    if restore:
        try: src.parent.rmdir()
        except OSError: pass
