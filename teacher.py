import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from accounts.models import User, Profile


def reset_parents():
    print("=" * 60)
    print("🧹 RESETTING PARENTS")
    print("=" * 60)

    # ---- Show existing parents ----
    old_parents = User.objects.filter(role='PARENT')
    print(f"\n📋 Existing parents ({old_parents.count()}):")
    for p in old_parents:
        print(f"    - {p.email:30} | {p.get_full_name()}")

    # ---- Delete old parents ----
    if old_parents.exists():
        print("\n🗑 Deleting old parents...")

        # Delete their Profile rows
        Profile.objects.filter(user__role='PARENT').delete()

        # Delete the user accounts
        count = old_parents.count()
        old_parents.delete()
        print(f"  ✅ Deleted {count} old parent(s).")
    else:
        print("\n🔁 No existing parents to delete.")

    # ---- Create new parent ----
    print("\n👤 Creating new parent...")

    parent_email = 'parent1@school.com'
    parent_password = 'parent123'

    # If somehow the user still exists (e.g., superuser), delete it
    User.objects.filter(email=parent_email).delete()

    # Create user
    parent_user = User.objects.create_user(
        email=parent_email,
        password=parent_password,
        first_name='Ram',
        last_name='Sharma',
        role='PARENT',
        is_active=True,
    )
    print(f"  ✅ Created user: {parent_user.email}")

    # Create Profile
    profile, _ = Profile.objects.get_or_create(user=parent_user)

    # Link to first available student
    child = User.objects.filter(role='STUDENT', is_active=True).first()
    if child:
        profile.child = child
        profile.save()
        print(f"  ✅ Linked to child: {child.get_full_name()} ({child.email})")
    else:
        print("  ⚠️ No student found to link. You can link later in admin.")

    # ---- Final state ----
    print("\n" + "=" * 60)
    print("📊 FINAL STATE")
    print("=" * 60)
    print(f"  Total parents   : {User.objects.filter(role='PARENT').count()}")
    for p in User.objects.filter(role='PARENT'):
        prof = Profile.objects.filter(user=p).first()
        child_name = prof.child.get_full_name() if prof and prof.child else "—"
        print(f"    - {p.email:30} | {p.get_full_name():20} | child: {child_name}")

    print("\n🔑 Login credentials:")
    print(f"  Email    : {parent_email}")
    print(f"  Password : {parent_password}")

    print("\n" + "=" * 60)
    print("✅ RESET COMPLETE")
    print("=" * 60)


if __name__ == '__main__':
    reset_parents()