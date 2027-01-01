from .models import Notification
from django.db.models import Q
from django.utils import timezone


def notification_counts(request):
    if not request.user.is_authenticated:
        return {}
    from notices.models import Notice

    notices = Notice.objects.filter(
        is_active=True,
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=timezone.now())
    )
    if request.user.role == 'TEACHER':
        notices = notices.filter(audience__in=['ALL', 'TEACHERS'])
    elif request.user.role == 'STUDENT':
        notices = notices.filter(audience__in=['ALL', 'STUDENTS'])
        if hasattr(request.user, 'student_profile') and request.user.student_profile.section_id:
            notices = notices.filter(
                Q(target_grade__isnull=True)
                | Q(target_grade_id=request.user.student_profile.section.class_obj_id)
            )
        else:
            notices = notices.filter(target_grade__isnull=True)
    elif request.user.role == 'PARENT':
        notices = notices.filter(audience__in=['ALL', 'STUDENTS'])
    elif request.user.is_superuser or request.user.role in (
        'ADMIN', 'SUPER_ADMIN', 'PRINCIPAL',
    ):
        pass
    else:
        notices = notices.filter(audience='ALL')
    return {
        'unread_notification_count': Notification.objects.filter(
            recipient=request.user,
            is_read=False,
        ).count(),
        'active_notice_count': notices.count(),
        'navbar_notices': notices.order_by(
            '-is_pinned', '-date_posted'
        )[:5],
    }
