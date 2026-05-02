import os

def process_file(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()

    orig_content = content
    
    # Replace table prefixes
    content = content.replace('VI_IRLIB', 'VI_IRLIB')
    content = content.replace('VI_IRLIB', 'VI_IRLIB')
    
    # Replace column names
    content = content.replace('SECRET', 'SECRET')
    content = content.replace('secret', 'secret')
    
    # Replace system names
    content = content.replace('機構典藏系統', '機構典藏系統')
    content = content.replace('機構典藏系統', '機構典藏系統')
    content = content.replace('機構典藏系統', '機構典藏系統')
    
    # Replace search terms
    content = content.replace('關鍵字查詢', '關鍵字查詢')
    content = content.replace('關鍵字查詢', '關鍵字查詢')
    content = content.replace('關鍵字查詢', '關鍵字查詢')
    
    # Replace schema
    content = content.replace('IRLIB', 'IRLIB')
    content = content.replace('irlib', 'irlib')
    
    # Fix double dots
    content = content.replace('IRLIB.', 'IRLIB.')
    
    # In some places, they might have f"{schema}.VI_IRLIB", if schema is IRLIB, it becomes IRLIB.VI_IRLIB
    # Let's ensure no double dots occur due to string interpolation
    content = content.replace('{prefix}', '{prefix}') # If they do {prefix}VI_IRLIB, we fix it if prefix already has a dot
    # Actually wait, I shouldn't mess with {prefix} unless I know. The prompt says check the parameter combination ".".
    # I will look at where they use prefix.
    # In app/search/routes.py: SELECT * FROM {prefix}VI_IRLIB_REPORT_MAIN
    # So {prefix} is directly concatenated. If {prefix} is 'IRLIB.', then it is `IRLIB.VI_IRLIB..` which is perfect.
    
    if orig_content != content:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Updated: {filepath}")

for root, dirs, files in os.walk('.'):
    if 'venv' in root or '.git' in root or '__pycache__' in root:
        continue
    for file in files:
        if file.endswith(('.py', '.html', '.txt', '.json', '.sql', '.md', '.ini', '.env')):
            filepath = os.path.join(root, file)
            try:
                process_file(filepath)
            except Exception as e:
                print(f"Error reading {filepath}: {e}")

