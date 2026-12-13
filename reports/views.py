import csv

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from accounts.models import User
from academics.models import AcademicYear
from attendance.models import StudentAttendance
from exams.models import Result
from fees.models import Invoice
from students.models import Student


def _is_admin(user):
    return user.is_superuser or user.role in ('SUPER_ADMIN', 'ADMIN', 'PRINCIPAL')


@login_required
def report_dashboard(request):
    if not _is_admin(request.user):
        raise PermissionDenied
    return render(request, 'reports/dashboard.html', {
        'years': AcademicYear.objects.all(),
        'students': Student.objects.select_related(
            'user', 'section__class_obj', 'academic_year'
        ).order_by('roll_number'),
    })


@login_required
def attendance_csv(request):
    if not _is_admin(request.user):
        raise PermissionDenied
    date_from = request.GET.get('from')
    date_to = request.GET.get('to')
    records = StudentAttendance.objects.select_related(
        'student', 'section__class_obj', 'academic_year'
    ).order_by('-date', 'student__first_name')
    if date_from:
        records = records.filter(date__gte=date_from)
    if date_to:
        records = records.filter(date__lte=date_to)

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="attendance-report.csv"'
    writer = csv.writer(response)
    writer.writerow(['Date', 'Roll Number', 'Student', 'Class', 'Section', 'Status', 'Remarks'])
    for record in records:
        try:
            roll_number = record.student.student_profile.roll_number
        except Exception:
            roll_number = ''
        writer.writerow([
            record.date,
            roll_number,
            record.student.get_full_name(),
            record.section.class_obj.name,
            record.section.name,
            record.get_status_display(),
            record.remarks,
        ])
    return response


@login_required
def fee_collection_csv(request):
    if not _is_admin(request.user):
        raise PermissionDenied
    invoices = Invoice.objects.select_related(
        'student', 'fee_structure__category', 'fee_structure__class_obj',
        'fee_structure__academic_year'
    ).order_by('-created_at')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="fee-collection-report.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Invoice ID', 'Student', 'Class', 'Academic Year',
        'Category', 'Amount Due', 'Amount Paid', 'Balance', 'Status',
    ])
    for invoice in invoices:
        due = invoice.amount_due
        paid = invoice.amount_paid
        writer.writerow([
            invoice.pk,
            invoice.student.get_full_name(),
            invoice.fee_structure.class_obj.name,
            invoice.fee_structure.academic_year.name,
            invoice.fee_structure.category.name,
            due,
            paid,
            due - paid,
            invoice.get_status_display(),
        ])
    return response


@login_required
def results_csv(request):
    if not _is_admin(request.user):
        raise PermissionDenied
    results = Result.objects.select_related(
        'student',
        'submission__class_subject__subject',
        'submission__class_subject__class_obj',
        'academic_year',
    ).order_by('student__first_name', 'submission__exam_name')
    year_id = request.GET.get('year')
    if year_id:
        results = results.filter(academic_year_id=year_id)

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="exam-results-report.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Academic Year', 'Exam', 'Student', 'Roll Number',
        'Class', 'Subject', 'Obtained', 'Total', 'Percentage', 'Grade', 'Status', 'Published',
    ])
    for result in results:
        try:
            roll_number = result.student.student_profile.roll_number
        except Exception:
            roll_number = ''
        writer.writerow([
            result.academic_year.name,
            result.submission.exam_name,
            result.student.get_full_name(),
            roll_number,
            result.submission.class_subject.class_obj.name,
            result.submission.class_subject.subject.name,
            result.obtained_marks,
            result.total_marks,
            result.percentage,
            result.grade,
            'Pass' if result.is_pass else 'Fail',
            'Yes' if result.is_published else 'No',
        ])
    return response


@login_required
def student_report_card(request, student_id):
    student = get_object_or_404(
        Student.objects.select_related('user', 'section__class_obj', 'academic_year'),
        pk=student_id,
    )
    allowed = _is_admin(request.user)
    if request.user.role == 'STUDENT':
        allowed = request.user == student.user
    if request.user.role == 'PARENT':
        allowed = student.parents.filter(user=request.user).exists()
    if not allowed:
        raise PermissionDenied

    year = student.academic_year or AcademicYear.objects.filter(is_current=True).first()
    results = Result.objects.filter(
        student=student.user,
        is_published=True,
    ).select_related(
        'submission__class_subject__subject',
        'academic_year',
    )
    if year:
        results = results.filter(academic_year=year)
    results = results.order_by('submission__class_subject__subject__name')

    total_obtained = sum(float(result.obtained_marks) for result in results)
    total_max = sum(float(result.total_marks) for result in results)
    overall_percentage = round(total_obtained / total_max * 100, 2) if total_max else 0
    return render(request, 'reports/student_report_card.html', {
        'student': student,
        'academic_year': year,
        'results': results,
        'total_obtained': total_obtained,
        'total_max': total_max,
        'overall_percentage': overall_percentage,
        'print_date': timezone.localdate(),
    })
