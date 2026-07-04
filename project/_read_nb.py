import json
path = 'test/慧储行者邮箱出入库dify.ipynb'
with open(path, 'r', encoding='utf-8-sig') as f:
    nb = json.load(f)
# Print first 3000 chars of each cell
for i, cell in enumerate(nb['cells']):
    src = ''.join(cell['source'])
    print(f'===== Cell [{i}] ({len(src)} chars) =====')
    print(src[:3000])
    if len(src) > 3000:
        print(f'... ({len(src) - 3000} more chars)')
    print()
