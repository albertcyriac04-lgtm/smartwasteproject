import csv
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.utils import timezone
from .forms import UserRegisterForm, PickupRequestForm, ProfileEditForm, EditPickupRequestForm, CustomPasswordResetForm, CustomSetPasswordForm
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.views import PasswordResetView, PasswordResetDoneView, PasswordResetConfirmView, PasswordResetCompleteView
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.conf import settings
import json
from .models import Profile, PickupRequest, Payment, Bin
from django.views.decorators.http import require_POST
from io import BytesIO
import base64
# CSV export for filtered pickups
@login_required
def admin_report_csv(request):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    status_filter = request.GET.get('status', '')
    driver_filter = request.GET.get('driver', '')
    search_query = request.GET.get('q', '').strip()
    # Build queryset with same filters as the admin UI
    pickups_qs = PickupRequest.objects.select_related('citizen', 'driver').all()
    if status_filter:
        pickups_qs = pickups_qs.filter(status=status_filter)
    if driver_filter:
        pickups_qs = pickups_qs.filter(driver__id=driver_filter)
    if search_query:
        pickups_qs = pickups_qs.filter(
            Q(address__icontains=search_query) |
            Q(citizen__username__icontains=search_query)
        )

    # Generate an Excel .xlsx file using openpyxl (pure-Python)
    try:
        from openpyxl import Workbook
        from openpyxl.utils import get_column_letter
    except Exception:
        # If openpyxl is not installed, fall back to CSV
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="pickup_report.csv"'
        writer = csv.writer(response)
        writer.writerow(['ID', 'Citizen', 'Address', 'Date', 'Status', 'Driver'])
        for p in pickups_qs:
            writer.writerow([
                p.id, p.citizen.username, p.address, p.date, p.get_status_display(), p.driver.username if p.driver else ''
            ])
        return response

    wb = Workbook()
    ws = wb.active
    ws.title = 'Pickup Report'

    headers = ['ID', 'Citizen', 'Address', 'Date', 'Status', 'Driver']
    ws.append(headers)

    for p in pickups_qs.order_by('-created_at'):
        ws.append([
            p.id,
            p.citizen.username,
            p.address or '',
            p.date.isoformat() if getattr(p, 'date', None) else '',
            p.get_status_display(),
            p.driver.username if p.driver else ''
        ])

    # Auto-size columns (simple heuristic)
    for i, col in enumerate(ws.columns, 1):
        max_length = 0
        for cell in col:
            try:
                val = str(cell.value)
            except Exception:
                val = ''
            if val:
                max_length = max(max_length, len(val))
        adjusted_width = (max_length + 2)
        ws.column_dimensions[get_column_letter(i)].width = adjusted_width

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    response = HttpResponse(output.getvalue(), content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = 'attachment; filename="pickup_report.xlsx"'
    return response
# Admin report page
@login_required
def admin_report(request):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')

    # Filtering
    status_filter = request.GET.get('status', '')
    driver_filter = request.GET.get('driver', '')
    search_query = request.GET.get('q', '').strip()

    pickups_qs = PickupRequest.objects.select_related('citizen', 'driver').all()
    if status_filter:
        pickups_qs = pickups_qs.filter(status=status_filter)
    if driver_filter:
        pickups_qs = pickups_qs.filter(driver__id=driver_filter)
    if search_query:
        pickups_qs = pickups_qs.filter(
            Q(address__icontains=search_query) |
            Q(citizen__username__icontains=search_query)
        )

    # For filter forms
    try:
        all_statuses = PickupRequest.STATUS_CHOICES
    except Exception:
        # Fallback if model constant not present
        all_statuses = []
    all_drivers = Profile.objects.filter(role='driver').select_related('user').order_by('user__username')

    # Aggregates for charts/tables
    status_counts = pickups_qs.values('status').annotate(count=Count('id')).order_by('-count')
    driver_counts = pickups_qs.values('driver__username').annotate(count=Count('id')).order_by('-count')

    return render(request, 'pickup/admin_report.html', {
        'pickups': pickups_qs,
        'all_statuses': all_statuses,
        'all_drivers': all_drivers,
        'status_counts': status_counts,
        'driver_counts': driver_counts,
        'status_filter': status_filter,
        'driver_filter': driver_filter,
        'search_query': search_query,
    })


@login_required
def admin_report_pdf(request):
    """Generate a reliable PDF report using ReportLab (pure Python).

    This view intentionally avoids WeasyPrint/native deps to ensure it works
    in environments without cairo/pango installed.
    """
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')

    status_filter = request.GET.get('status', '')
    driver_filter = request.GET.get('driver', '')
    search_query = request.GET.get('q', '').strip()

    pickups_qs = PickupRequest.objects.select_related('citizen', 'driver').all()
    if status_filter:
        pickups_qs = pickups_qs.filter(status=status_filter)
    if driver_filter:
        pickups_qs = pickups_qs.filter(driver__id=driver_filter)
    if search_query:
        pickups_qs = pickups_qs.filter(
            Q(address__icontains=search_query) |
            Q(citizen__username__icontains=search_query)
        )

    # Aggregate counts
    status_counts = pickups_qs.values('status').annotate(count=Count('id')).order_by('-count')
    driver_counts = pickups_qs.values('driver__username').annotate(count=Count('id')).order_by('-count')

    # Build PDF with ReportLab
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage

        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=18)
        styles = getSampleStyleSheet()
        elements = []

        elements.append(Paragraph('SmartWaste — Pickup Report', styles['Title']))
        elements.append(Spacer(1, 12))

        # Filters summary
        filter_lines = []
        if status_filter:
            filter_lines.append(f'Status: {status_filter}')
        if driver_filter:
            try:
                from django.contrib.auth import get_user_model
                User = get_user_model()
                d = User.objects.filter(id=driver_filter).first()
                driver_name = d.username if d else driver_filter
            except Exception:
                driver_name = driver_filter
            filter_lines.append(f'Driver: {driver_name}')
        if search_query:
            filter_lines.append(f'Search: {search_query}')
        if filter_lines:
            elements.append(Paragraph('Filters: ' + ' | '.join(filter_lines), styles['Normal']))
            elements.append(Spacer(1, 12))

        # Attempt to generate a bar chart image for status counts and include it
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            labels = [str(row.get('status', '')).title() for row in status_counts]
            counts = [int(row.get('count', 0)) for row in status_counts]
            if labels and counts:
                fig, ax = plt.subplots(figsize=(6, 2.5))
                ax.bar(labels, counts, color='#10b981')
                ax.set_title('Pickup Requests by Status')
                ax.set_ylabel('Count')
                ax.set_xlabel('')
                plt.tight_layout()
                chart_buf = BytesIO()
                fig.savefig(chart_buf, format='png', dpi=150)
                plt.close(fig)
                chart_buf.seek(0)
                from reportlab.lib.utils import ImageReader
                img_reader = ImageReader(chart_buf)
                elements.append(Spacer(1, 12))
                elements.append(RLImage(img_reader, width=400, height=150))
                elements.append(Spacer(1, 12))
        except Exception:
            # If matplotlib isn't available or chart generation fails, continue without chart
            pass

        # Pickup requests table
        elements.append(Paragraph('Pickup Requests', styles['Heading2']))
        data = [['ID', 'Citizen', 'Address', 'Date', 'Status', 'Driver']]
        for p in pickups_qs.order_by('-created_at'):
            driver_name = p.driver.username if p.driver else 'Unassigned'
            data.append([str(p.id), p.citizen.username, (p.address or '')[:80], str(p.date), p.get_status_display(), driver_name])

        tbl = Table(data, repeatRows=1, colWidths=[40, 80, 200, 60, 80, 60])
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f3f4f6')),
            ('GRID', (0, 0), (-1, -1), 0.25, colors.grey),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ]))
        elements.append(tbl)
        elements.append(Spacer(1, 18))

        # Status counts
        elements.append(Paragraph('Pickup Requests by Status', styles['Heading2']))
        sdata = [['Status', 'Count']]
        for row in status_counts:
            sdata.append([row.get('status', 'unknown'), str(row.get('count', 0))])
        stbl = Table(sdata, colWidths=[200, 60])
        stbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f3f4f6')),
            ('GRID', (0,0), (-1,-1), 0.25, colors.grey),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold')
        ]))
        elements.append(stbl)
        elements.append(Spacer(1, 12))

        # Driver counts
        elements.append(Paragraph('Pickup Requests Assigned to Driver', styles['Heading2']))
        ddata = [['Driver', 'Count']]
        for row in driver_counts:
            ddata.append([row.get('driver__username') or 'Unassigned', str(row.get('count', 0))])
        dtbl = Table(ddata, colWidths=[260, 60])
        dtbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#f3f4f6')),
            ('GRID', (0,0), (-1,-1), 0.25, colors.grey),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold')
        ]))
        elements.append(dtbl)

        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()
    except Exception as e:
        import logging
        logging.exception('ReportLab PDF generation failed: %s', e)
        messages.error(request, 'PDF generation failed on the server. Please contact the administrator.')
        return redirect('pickup:admin_report')

    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="pickup_report.pdf"'
    return response
@login_required
def admin_manage(request):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')

    # Handle POST requests
    if request.method == 'POST':
        # Handle bulk deletions
        user_ids = request.POST.getlist('delete_users')
        pickup_ids = request.POST.getlist('delete_pickups')
        bin_ids = request.POST.getlist('delete_bins')
        
        deleted_users = 0
        deleted_pickups = 0
        deleted_bins = 0
        
        if user_ids:
            from django.contrib.auth import get_user_model
            UserModel = get_user_model()
            qs = UserModel.objects.filter(id__in=user_ids)
            deleted_users = qs.count()
            qs.delete()
        if pickup_ids:
            qs = PickupRequest.objects.filter(id__in=pickup_ids)
            deleted_pickups = qs.count()
            qs.delete()
        if bin_ids:
            qs = Bin.objects.filter(id__in=bin_ids)
            deleted_bins = qs.count()
            qs.delete()
        
        # Handle bin creation
        if 'create_bin' in request.POST:
            bin_type = request.POST.get('bin_type')
            capacity_liters = request.POST.get('capacity_liters')
            citizen_id = request.POST.get('new_bin_citizen_id')
            installed_at = request.POST.get('installed_at')
            
            if bin_type and capacity_liters:
                try:
                    from datetime import date
                    bin_obj = Bin.objects.create(
                        bin_type=bin_type,
                        capacity_liters=int(capacity_liters),
                        installed_at=installed_at if installed_at else None,
                        is_active=True
                    )
                    
                    if citizen_id:
                        citizen = User.objects.get(id=citizen_id)
                        bin_obj.citizen = citizen
                        bin_obj.save()
                        messages.success(request, f'Bin {bin_obj.identifier} created and assigned to {citizen.username}')
                    else:
                        messages.success(request, f'Bin {bin_obj.identifier} created successfully')
                except User.DoesNotExist:
                    messages.error(request, 'Invalid citizen')
                except Exception as e:
                    messages.error(request, f'Error creating bin: {str(e)}')
        
        # Handle bin assignment
        if 'assign_bin' in request.POST:
            bin_id = request.POST.get('bin_id')
            citizen_id = request.POST.get('citizen_id')
            if bin_id and citizen_id:
                try:
                    bin_obj = Bin.objects.get(id=bin_id)
                    citizen = User.objects.get(id=citizen_id)
                    bin_obj.citizen = citizen
                    bin_obj.save()
                    messages.success(request, f'Bin {bin_obj.identifier} assigned to {citizen.username}')
                except (Bin.DoesNotExist, User.DoesNotExist):
                    messages.error(request, 'Invalid bin or citizen')
        
        # Handle pickup request creation
        if 'create_pickup' in request.POST:
            citizen_id = request.POST.get('citizen_id')
            waste_type = request.POST.get('waste_type')
            date = request.POST.get('date')
            address = request.POST.get('address', '')
            
            if citizen_id and waste_type and date:
                try:
                    citizen = User.objects.get(id=citizen_id)
                    pickup = PickupRequest.objects.create(
                        citizen=citizen,
                        waste_type=waste_type,
                        date=date,
                        address=address,
                        status='requested'
                    )
                    messages.success(request, f'Pickup request #{pickup.id} created for {citizen.username}')
                except User.DoesNotExist:
                    messages.error(request, 'Invalid citizen')
                except Exception as e:
                    messages.error(request, f'Error creating pickup: {str(e)}')
        
        # Handle driver assignment
        if 'assign_driver' in request.POST:
            pickup_id = request.POST.get('pickup_id')
            driver_id = request.POST.get('driver_id')
            if pickup_id and driver_id:
                try:
                    pickup = PickupRequest.objects.get(id=pickup_id)
                    driver = User.objects.get(id=driver_id)
                    pickup.driver = driver
                    pickup.status = 'assigned'
                    pickup.save()
                    messages.success(request, f'Driver {driver.username} assigned to pickup #{pickup.id}')
                except (PickupRequest.DoesNotExist, User.DoesNotExist):
                    messages.error(request, 'Invalid pickup or driver')
        
        if deleted_users:
            messages.success(request, f"Deleted {deleted_users} user(s)")
        if deleted_pickups:
            messages.success(request, f"Deleted {deleted_pickups} pickup request(s)")
        if deleted_bins:
            messages.success(request, f"Deleted {deleted_bins} bin(s)")
        
        return redirect('pickup:admin_manage')
    
    # Separate citizens and drivers for better organization
    citizens = Profile.objects.filter(role='citizen').select_related('user').order_by('user__username')
    drivers = Profile.objects.filter(role='driver').select_related('user').order_by('user__username')
    pickups = PickupRequest.objects.select_related('citizen', 'driver').all().order_by('-created_at')
    bins = Bin.objects.select_related('citizen').all().order_by('-id')
    
    return render(request, 'pickup/admin_manage.html', {
        'citizens': citizens, 
        'drivers': drivers, 
        'pickups': pickups,
        'bins': bins
    })

# Edit user (role)
@login_required
def admin_edit_user(request, user_id):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    user = get_object_or_404(get_user_model(), pk=user_id)
    user_profile, _ = Profile.objects.get_or_create(user=user, defaults={'role': 'citizen'})
    if request.method == 'POST':
        new_role = request.POST.get('role')
        user_profile.role = new_role
        user_profile.save()
        messages.success(request, 'User updated')
        return redirect('pickup:admin_manage')
    return render(request, 'pickup/admin_edit_user.html', {'user': user, 'profile': user_profile})

# Delete user
@login_required
def admin_delete_user(request, user_id):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    user = get_object_or_404(get_user_model(), pk=user_id)
    if request.method == 'POST':
        user.delete()
        messages.success(request, 'User deleted')
        return redirect('pickup:admin_manage')
    return render(request, 'pickup/admin_confirm_delete.html', {'user': user})

# Edit pickup request
@login_required
def admin_edit_pickup(request, pk):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    pickup = get_object_or_404(PickupRequest, pk=pk)
    if request.method == 'POST':
        pickup.house_number = request.POST.get('house_number', '')
        pickup.place = request.POST.get('place', '')
        pickup.street = request.POST.get('street', '')
        pickup.locality = request.POST.get('locality', '')
        pickup.city = request.POST.get('city', '')
        pickup.address = request.POST.get('address', '')
        pickup.waste_type = request.POST.get('waste_type')
        pickup.date = request.POST.get('date')
        pickup.status = request.POST.get('status')
        pickup.save()
        messages.success(request, 'Pickup updated')
        return redirect('pickup:admin_manage')
    return render(request, 'pickup/admin_edit_pickup.html', {'pickup': pickup})

# Delete pickup request
@login_required
def admin_delete_pickup(request, pk):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    pickup = get_object_or_404(PickupRequest, pk=pk)
    if request.method == 'POST':
        pickup.delete()
        messages.success(request, 'Pickup deleted')
        return redirect('pickup:admin_manage')
    return render(request, 'pickup/admin_confirm_delete_pickup.html', {'pickup': pickup})


def home(request):
    if request.user.is_authenticated:
        try:
            role = request.user.profile.role
        except Profile.DoesNotExist:
            role = 'citizen'
        if role == 'citizen':
            return redirect('pickup:citizen_dashboard')
        elif role == 'driver':
            return redirect('pickup:driver_dashboard')
        else:
            return redirect('pickup:admin_manage')
    return redirect('pickup:login')


def public_homepage(request):
    context = {
        'title': 'SmartWaste',
        'tagline': 'Smarter, cleaner cities with data‑driven waste management',
        'hero_image_url': 'https://images.unsplash.com/photo-1501785888041-af3ef285b470?q=80&w=1600&auto=format&fit=crop',
    }
    return render(request, 'pickup/homepage.html', context)


def user_login(request):
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()
        password = request.POST.get('password') or ''
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            messages.success(request, 'Logged in successfully')
            # Redirect by role
            profile, _ = Profile.objects.get_or_create(user=user, defaults={'role': 'citizen'})
            if profile.role == 'citizen':
                return redirect('pickup:citizen_dashboard')
            if profile.role == 'driver':
                return redirect('pickup:driver_dashboard')
            if profile.role == 'admin' or user.is_staff:
                return redirect('pickup:admin_manage')
            return redirect('pickup:home')
        else:
            messages.error(request, 'Invalid credentials. If you forgot your password, please contact admin at admin@gmail.com')
    return render(request, 'pickup/login.html')


def user_logout(request):
    logout(request)
    messages.success(request, 'Logged out')
    return redirect('pickup:login')


def register(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            role = form.cleaned_data.get('role')
            
            # Get address fields from form
            address_data = {
                'role': role,
                'house_number': form.cleaned_data.get('house_number', ''),
                'place': form.cleaned_data.get('place', ''),
                'street': form.cleaned_data.get('street', ''),
                'locality': form.cleaned_data.get('locality', ''),
                'city': form.cleaned_data.get('city', ''),
            }
            
            # Avoid duplicate Profile if signals already created one
            Profile.objects.update_or_create(user=user, defaults=address_data)
            messages.success(request, 'Account created successfully. You can now log in.')
            return redirect('pickup:login')
    else:
        form = UserRegisterForm()
    return render(request, 'pickup/register.html', {'form': form})


@login_required
def citizen_dashboard(request):
    # Ensure the user has a profile
    profile, created = Profile.objects.get_or_create(user=request.user, defaults={'role': 'citizen'})
    if profile.role != 'citizen':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    
    from datetime import date
    month_start = date.today().replace(day=1)
    has_active_subscription = Payment.objects.filter(citizen=request.user, month__gte=month_start, status='success').exists()
    
    # Get all requests
    requests = PickupRequest.objects.filter(citizen=request.user).order_by('-created_at')
    
    # Filter requests by status
    pending_requests = requests.filter(status='requested')
    completed_requests = requests.filter(status='collected')
    
    # Get bins
    bins = Bin.objects.filter(citizen=request.user, is_active=True).order_by('identifier')
    
    context = {
        'requests': requests,
        'pending_requests': pending_requests,
        'completed_requests': completed_requests,
        'has_active_subscription': has_active_subscription,
        'bins': bins
    }
    
    return render(request, 'pickup/citizen_dashboard.html', context)


@login_required
def create_pickup(request):
    if request.user.profile.role != 'citizen':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    # Require active subscription for current month
    from datetime import date
    month_start = date.today().replace(day=1)
    has_active = Payment.objects.filter(citizen=request.user, month__gte=month_start, status='success').exists()
    if not has_active:
        messages.error(request, 'Active subscription required to request pickup. Please subscribe.')
        return redirect('pickup:subscribe')
    if request.method == 'POST':
        form = PickupRequestForm(request.POST)
        if form.is_valid():
            pr = form.save(commit=False)
            pr.citizen = request.user
            pr.status = 'requested'
            
            # Set address fields from form or use profile data as fallback
            profile = request.user.profile
            pr.house_number = form.cleaned_data.get('house_number') or getattr(profile, 'house_number', '')
            pr.place = form.cleaned_data.get('place') or getattr(profile, 'place', '')
            pr.street = form.cleaned_data.get('street') or getattr(profile, 'street', '')
            pr.locality = form.cleaned_data.get('locality') or getattr(profile, 'locality', '')
            pr.city = form.cleaned_data.get('city') or getattr(profile, 'city', '')
            pr.address = getattr(profile, 'address', '')  # Keep legacy field
            
            pr.save()
            messages.success(request, 'Pickup requested successfully')
            return redirect('pickup:citizen_dashboard')
    else:
        form = PickupRequestForm()
        # Pre-populate with profile address data
        profile = request.user.profile
        if profile:
            form.fields['house_number'].initial = getattr(profile, 'house_number', '')
            form.fields['place'].initial = getattr(profile, 'place', '')
            form.fields['street'].initial = getattr(profile, 'street', '')
            form.fields['locality'].initial = getattr(profile, 'locality', '')
            form.fields['city'].initial = getattr(profile, 'city', '')
    # Add client-side min date (today + 3 days)
    from datetime import date, timedelta
    form.fields['date'].widget.attrs['min'] = (date.today() + timedelta(days=3)).strftime('%Y-%m-%d')
    return render(request, 'pickup/create_pickup.html', {'form': form})


@login_required
def subscribe(request):
    if request.user.profile.role != 'citizen':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    from datetime import date
    month_start = date.today().replace(day=1)
    if request.method == 'POST':
        import uuid
        Payment.objects.update_or_create(
            citizen=request.user,
            month=month_start,
            defaults={
                'amount_rupees': 200,
                'transaction_id': f'TXN-{uuid.uuid4().hex[:12]}',
                'method': 'online',
                'status': 'success',
            },
        )
        messages.success(request, 'Subscription activated for this month.')
        return redirect('pickup:citizen_dashboard')
    already_active = Payment.objects.filter(citizen=request.user, month__gte=month_start, status='success').exists()
    return render(request, 'pickup/subscribe.html', {'already_active': already_active})


@login_required
def driver_dashboard(request):
    profile, created = Profile.objects.get_or_create(user=request.user, defaults={'role': 'driver'})
    if profile.role != 'driver':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    
    # Get today's pickups
    today = timezone.now().date()
    pickups = PickupRequest.objects.filter(
        driver=request.user,
        status__in=['assigned', 'in_progress'],
        date=today
    ).order_by('date')
    
    # Calculate daily capacity statistics
    total_pickups = pickups.count()
    remaining_capacity = max(0, 50 - total_pickups)
    daily_capacity_percentage = (total_pickups / 50) * 100 if total_pickups > 0 else 0
    
    # Estimate total time (5 minutes per pickup + travel time)
    estimated_time = total_pickups * 5  # Base time for pickups
    
    context = {
        'pickups': pickups,
        'total_pickups': total_pickups,
        'remaining_capacity': remaining_capacity,
        'daily_capacity_percentage': daily_capacity_percentage,
        'estimated_time': estimated_time,
        'today': today
    }
    
    return render(request, 'pickup/driver_dashboard.html', context)


@login_required
def admin_dashboard(request):
    profile, created = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    
    # Get all pickups
    pickups = PickupRequest.objects.all().order_by('-created_at')
    
    # Calculate statistics
    total_pickups = pickups.count()
    pending_pickups = pickups.filter(status='requested').count()
    
    # Count active drivers (drivers with assigned pickups today)
    today = timezone.now().date()
    active_drivers = User.objects.filter(
        profile__role='driver',
        assigned_pickups__date=today,
        assigned_pickups__status__in=['assigned', 'in_progress']
    ).distinct().count()
    
    # Count total citizens
    total_citizens = User.objects.filter(profile__role='citizen').count()
    
    # Get drivers for the existing template
    drivers = Profile.objects.filter(role='driver').select_related('user')
    
    context = {
        'pickups': pickups,
        'drivers': drivers,
        'total_pickups': total_pickups,
        'pending_pickups': pending_pickups,
        'active_drivers': active_drivers,
        'total_citizens': total_citizens
    }
    
    return render(request, 'pickup/admin_dashboard.html', context)


@login_required
def assign_driver(request, pk):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    pickup = get_object_or_404(PickupRequest, pk=pk)
    drivers = Profile.objects.filter(role='driver').select_related('user')
    if request.method == 'POST':
        driver_id = request.POST.get('driver')
        driver = get_object_or_404(User, pk=driver_id)
        pickup.driver = driver
        pickup.status = 'assigned'
        pickup.save()
        messages.success(request, 'Driver assigned')
        return redirect('pickup:admin_manage')
    return render(request, 'pickup/admin_assign_driver.html', {'pickup': pickup, 'drivers': drivers})


@login_required
def mark_collected(request, pk):
    pickup = get_object_or_404(PickupRequest, pk=pk)
    if request.user.profile.role != 'driver' or pickup.driver != request.user:
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    pickup.status = 'collected'
    pickup.save()
    messages.success(request, 'Marked as collected')
    return redirect('pickup:driver_dashboard')


# Profile edit (citizen, driver, admin)
@login_required
def edit_profile(request):
    user = request.user
    if request.method == 'POST':
        form = ProfileEditForm(request.POST, instance=user)
        if form.is_valid():
            form.save()
            # Persist address fields on Profile
            profile_data = {
                'role': getattr(user.profile, 'role', 'citizen'),
                'house_number': form.cleaned_data.get('house_number', ''),
                'place': form.cleaned_data.get('place', ''),
                'street': form.cleaned_data.get('street', ''),
                'locality': form.cleaned_data.get('locality', ''),
                'city': form.cleaned_data.get('city', ''),
                'address': form.cleaned_data.get('address', ''),
            }
            Profile.objects.update_or_create(user=user, defaults=profile_data)
            messages.success(request, 'Profile updated successfully')
            return redirect('pickup:edit_profile')
    else:
        # Initialize form with current profile data
        profile = getattr(user, 'profile', None)
        initial_data = {
            'address': getattr(profile, 'address', '') if profile else '',
            'house_number': getattr(profile, 'house_number', '') if profile else '',
            'place': getattr(profile, 'place', '') if profile else '',
            'street': getattr(profile, 'street', '') if profile else '',
            'locality': getattr(profile, 'locality', '') if profile else '',
            'city': getattr(profile, 'city', '') if profile else '',
        }
        form = ProfileEditForm(instance=user, initial=initial_data)
    return render(request, 'pickup/edit_profile.html', {'form': form})


# Change password (citizen, driver, admin)
@login_required
def change_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password changed successfully')
            return redirect('pickup:change_password')
        else:
            messages.error(request, 'Please correct the error(s) below.')
    else:
        form = PasswordChangeForm(user=request.user)
    return render(request, 'pickup/change_password.html', {'form': form})


# Citizen actions: delete request and edit request date
@login_required
@require_POST
def citizen_delete_pickup(request, pk):
    pickup = get_object_or_404(PickupRequest, pk=pk, citizen=request.user)
    if pickup.status != 'requested':
        messages.error(request, 'Only requests with status "Requested" can be deleted.')
        return redirect('pickup:citizen_dashboard')
    pickup.delete()
    messages.success(request, 'Pickup request deleted')
    return redirect('pickup:citizen_dashboard')


@login_required
@require_POST
def citizen_edit_pickup_date(request, pk):
    pickup = get_object_or_404(PickupRequest, pk=pk, citizen=request.user)
    if pickup.status != 'requested':
        messages.error(request, 'Only requests with status "Requested" can be edited.')
        return redirect('pickup:citizen_dashboard')
    new_date_str = (request.POST.get('date') or '').strip()
    if not new_date_str:
        messages.error(request, 'Please provide a valid date.')
        return redirect('pickup:citizen_dashboard')
    # Validate at least 3 days from today
    from datetime import date, timedelta
    try:
        year, month, day = map(int, new_date_str.split('-'))
        new_date = date(year, month, day)
    except Exception:
        messages.error(request, 'Invalid date format.')
        return redirect('pickup:citizen_dashboard')
    min_date = date.today() + timedelta(days=3)
    if new_date < min_date:
        messages.error(request, f'Date must be at least 3 days from today (min: {min_date}).')
        return redirect('pickup:citizen_dashboard')
    pickup.date = new_date
    pickup.save()
    messages.success(request, 'Pickup date updated')
    return redirect('pickup:citizen_dashboard')


@login_required
def citizen_edit_pickup(request, pk):
    """Edit pickup request details"""
    pickup = get_object_or_404(PickupRequest, pk=pk, citizen=request.user)
    
    # Only allow editing if status is 'requested'
    if pickup.status != 'requested':
        messages.error(request, 'Only requests with status "Requested" can be edited.')
        return redirect('pickup:citizen_dashboard')
    
    if request.method == 'POST':
        form = EditPickupRequestForm(request.POST, instance=pickup)
        if form.is_valid():
            # Update coordinates if address changed
            if form.cleaned_data.get('address') != pickup.address:
                # You might want to geocode the new address here
                # For now, we'll keep the existing coordinates
                pass
            
            form.save()
            messages.success(request, f'Pickup request #{pickup.id} updated successfully!')
            return redirect('pickup:citizen_dashboard')
    else:
        form = EditPickupRequestForm(instance=pickup)
    
    context = {
        'form': form,
        'pickup': pickup,
        'title': f'Edit Pickup Request #{pickup.id}'
    }
    
    return render(request, 'pickup/edit_pickup_request.html', context)


# Staff/Admin: update pickup status inline
@login_required
@require_POST
def staff_update_pickup_status(request, pk):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin' and not request.user.is_staff:
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    pickup = get_object_or_404(PickupRequest, pk=pk)
    new_status = (request.POST.get('status') or '').strip()
    valid_statuses = {s for s, _ in PickupRequest.STATUS_CHOICES}
    if new_status not in valid_statuses:
        messages.error(request, 'Invalid status selected')
        return redirect('pickup:admin_manage')
    pickup.status = new_status
    pickup.save()
    messages.success(request, 'Pickup status updated')
    return redirect('pickup:admin_manage')




# Admin: Bulk assign pickups to drivers with capacity checking
@login_required
def admin_bulk_assign_pickups(request):
    """Admin interface for bulk assigning pickups to drivers"""
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin' and not request.user.is_staff:
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    
    # Get unassigned pickups for today
    today = timezone.now().date()
    unassigned_pickups = PickupRequest.objects.filter(
        status='requested',
        date=today,
        driver__isnull=True
    ).order_by('date', 'created_at')
    
    # Get all drivers
    drivers = User.objects.filter(profile__role='driver').select_related('profile')
    
    # Calculate driver capacities
    driver_capacities = []
    for driver in drivers:
        assigned_count = PickupRequest.objects.filter(
            driver=driver,
            status__in=['assigned', 'in_progress'],
            date=today
        ).count()
        
        driver_capacities.append({
            'driver': driver,
            'assigned_count': assigned_count,
            'remaining_capacity': max(0, 50 - assigned_count),
            'capacity_percentage': (assigned_count / 50) * 100
        })
    
    context = {
        'unassigned_pickups': unassigned_pickups,
        'driver_capacities': driver_capacities,
        'today': today,
        'total_unassigned': unassigned_pickups.count()
    }
    
    return render(request, 'pickup/admin_bulk_assign.html', context)


@login_required
@require_POST
def admin_bulk_assign_action(request):
    """Process bulk assignment of pickups to drivers"""
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin' and not request.user.is_staff:
        return JsonResponse({'error': 'Access denied'}, status=403)
    
    try:
        data = json.loads(request.body)
        driver_id = data.get('driver_id')
        pickup_ids = data.get('pickup_ids', [])
        
        if not driver_id or not pickup_ids:
            return JsonResponse({'error': 'Driver ID and pickup IDs are required'}, status=400)
        
        driver = get_object_or_404(User, id=driver_id, profile__role='driver')
        
        # Check current driver capacity
        today = timezone.now().date()
        current_assigned = PickupRequest.objects.filter(
            driver=driver,
            status__in=['assigned', 'in_progress'],
            date=today
        ).count()
        
        remaining_capacity = 50 - current_assigned
        
        if len(pickup_ids) > remaining_capacity:
            return JsonResponse({
                'error': f'Driver can only handle {remaining_capacity} more pickups today (max 50)',
                'remaining_capacity': remaining_capacity
            }, status=400)
        
        # Assign pickups
        assigned_count = 0
        for pickup_id in pickup_ids:
            try:
                pickup = PickupRequest.objects.get(
                    id=pickup_id,
                    status='requested',
                    driver__isnull=True,
                    date=today
                )
                pickup.driver = driver
                pickup.status = 'assigned'
                pickup.save()
                assigned_count += 1
            except PickupRequest.DoesNotExist:
                continue
        
        return JsonResponse({
            'success': True,
            'assigned_count': assigned_count,
            'driver_name': driver.username,
            'remaining_capacity': remaining_capacity - assigned_count
        })
        
    except (ValueError, KeyError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid request data'}, status=400)




# Password Reset Views
class CustomPasswordResetView(PasswordResetView):
    """Custom password reset view with Gmail SMTP"""
    form_class = CustomPasswordResetForm
    template_name = 'pickup/password_reset.html'
    email_template_name = 'pickup/password_reset_email.html'
    subject_template_name = 'pickup/password_reset_subject.txt'
    success_url = '/password-reset/done/'
    
    def form_valid(self, form):
        """Override to send custom email"""
        email = form.cleaned_data['email']
        try:
            user = User.objects.get(email=email)
            
            # Generate token and uid
            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            
            # Create reset URL
            reset_url = f"{self.request.scheme}://{self.request.get_host()}/password-reset/confirm/{uid}/{token}/"
            
            # Send email
            subject = 'Password Reset Request - SmartWaste'
            message = render_to_string('pickup/password_reset_email.html', {
                'user': user,
                'reset_url': reset_url,
                'site_name': 'SmartWaste',
            })
            
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [email],
                fail_silently=False,
                html_message=message,
            )
            
            messages.success(self.request, 'Password reset email sent successfully!')
            return super().form_valid(form)
            
        except User.DoesNotExist:
            messages.error(self.request, 'No account found with this email address.')
            return self.form_invalid(form)


class CustomPasswordResetDoneView(PasswordResetDoneView):
    """Custom password reset done view"""
    template_name = 'pickup/password_reset_done.html'


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    """Custom password reset confirm view"""
    form_class = CustomSetPasswordForm
    template_name = 'pickup/password_reset_confirm.html'
    success_url = '/password-reset/complete/'


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    """Custom password reset complete view"""
    template_name = 'pickup/password_reset_complete.html'


