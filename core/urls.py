from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path('', RedirectView.as_view(url='/auth/login/', permanent=False), name='home'),

    path('admin/', admin.site.urls),

    path('auth/', include('accounts.urls')),
    path('academics/', include('academics.urls')),
    path('teachers/', include('teachers.urls')),
    path('students/', include('students.urls')),
    path('attendance/', include('attendance.urls')),
    path('exams/', include('exams.urls')),
    path('timetable/', include('timetable.urls')),
    path('notices/', include('notices.urls')),
    path('fees/',include('fees.urls')),
    path('library/',include('library.urls')),
    path('notifications/', include('notifications.urls')),
    path('reports/', include('reports.urls')),
    

]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)