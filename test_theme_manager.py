from app.theme_manager import ThemeManager
themes = ThemeManager.load_all()
for th in themes:
    print(th.keys())
