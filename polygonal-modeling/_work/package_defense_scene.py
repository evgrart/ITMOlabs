from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image


root = Path(r'D:\polyg')
project = root / 'Локация_для_защиты'
blend = project / 'Комнаты_артема_игровой_блокинг.blend'
cache = project / ('blendcache_' + blend.stem)
renders = sorted((project / 'Рендеры').glob('*.png'))
cache_files = sorted(cache.glob('*.bphys'))
assert len(renders) == 3 and len(cache_files) == 200 and blend.is_file()
for path in renders:
    with Image.open(path) as image:
        assert image.size == (1320, 990)
        image.convert('RGB').resize((792, 594)).save(root / '_work' / (path.stem + '_final_review.jpg'), quality=93)
    with Image.open(path) as image:
        image.verify()

archive = root / 'Локация_для_защиты.zip'
with ZipFile(archive, 'w', compression=ZIP_DEFLATED, compresslevel=6) as zip_file:
    for path in [blend, *renders, *cache_files]:
        zip_file.write(path, path.relative_to(root))
with ZipFile(archive) as zip_file:
    assert len(zip_file.namelist()) == 204 and zip_file.testzip() is None
print('Archive verified with 3 renders and 200 cloth cache frames.')
