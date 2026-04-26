from werkzeug.security import check_password_hash, generate_password_hash
pw = 'pbkdf2:sha256:1000000$kh43hbrY8hWjIAGE$9a42a96b2cd4c54265e5969a2100b93873ee42005a97bfe18dacc2984ade5e08'
print(check_password_hash(pw, 'admin123'))
