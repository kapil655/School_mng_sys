import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from accounts.models import User
from django.contrib.auth import authenticate

print("=" * 60)
print("ALL USERS")
print("=" * 60)
for u in User.objects.order_by('role', 'email'):
    print(f"{u.email:32} role={u.role:12} active={u.is_active} superuser={u.is_superuser}")

print("\n" + "=" * 60)
print("LOGIN TESTS")
print("=" * 60)
tests = [
    ('student1@school.com', 'student123'),
    ('teacher1@school.com', 'teacher123'),
]
for email, pw in tests:
    u = authenticate(username=email, password=pw)
    if u:
        print(f"✅ {email} / {pw} → OK (role={u.role})")
    else:
        print(f"❌ {email} / {pw} → FAILED")

print("\n" + "=" * 60)
print("FIX SUGGESTIONS")
print("=" * 60)
for email, pw in tests:
    u = User.objects.filter(email=email).first()
    if not u:
        print(f"❌ {email} does not exist → recreate needed")
    elif not u.check_password(pw):
        print(f"⚠️ {email} exists but password '{pw}' doesn't match → reset needed")
    elif not u.is_active:
        print(f"⚠️ {email} is inactive → u.is_active = True; u.save()")
    else:
        print(f"✅ {email} is fully correct — login should work in browser")    