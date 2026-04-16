import sys
files = [
    'app.py',
    'utils/database.py',
    'pages/auth.py',
    'pages/admin.py',
    'pages/dashboard.py',
    'pages/commuter.py',
    'pages/private_ride.py',
    'pages/live_tickets.py',
]
errors = []
for f in files:
    try:
        with open(f, encoding='utf-8') as fh:
            compile(fh.read(), f, 'exec')
        print(f'  OK  {f}')
    except SyntaxError as e:
        errors.append((f, e))
        print(f'  ERR {f}  line {e.lineno}: {e.msg}')
print()
print('All good!' if not errors else f'{len(errors)} file(s) have syntax errors.')
