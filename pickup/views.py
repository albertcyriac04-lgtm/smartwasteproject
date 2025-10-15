import csv
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.utils import timezone
from .forms import UserRegisterForm, PickupRequestForm
from .models import Profile, PickupRequest, Payment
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
    pickups = PickupRequest.objects.all()
    if status_filter:
        pickups = pickups.filter(status=status_filter)
    if driver_filter:
        pickups = pickups.filter(driver__id=driver_filter)
    if search_query:
        pickups = pickups.filter(
            Q(address__icontains=search_query) |
            Q(citizen__username__icontains=search_query)
        )
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="pickup_report.csv"'
    writer = csv.writer(response)
    writer.writerow(['ID', 'Citizen', 'Address', 'Date', 'Status', 'Driver'])
    for p in pickups:
        writer.writerow([
            p.id, p.citizen.username, p.address, p.date, p.get_status_display(), p.driver.username if p.driver else ''
        ])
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
    pickups = PickupRequest.objects.all()
    if status_filter:
        pickups = pickups.filter(status=status_filter)
    if driver_filter:
        pickups = pickups.filter(driver__id=driver_filter)
    if search_query:
        pickups = pickups.filter(
            Q(address__icontains=search_query) |
            Q(citizen__username__icontains=search_query)
        )
    # Stats by status
    status_counts = PickupRequest.objects.values('status').annotate(count=Count('id'))
    # Stats by driver
    driver_counts = PickupRequest.objects.values('driver__username').annotate(count=Count('id')).order_by('-count')
    # For filter dropdowns
    all_statuses = PickupRequest.STATUS_CHOICES
    all_drivers = Profile.objects.filter(role='driver').select_related('user')
    return render(request, 'pickup/admin_report.html', {
        'status_counts': status_counts,
        'driver_counts': driver_counts,
        'pickups': pickups.order_by('-created_at'),
        'all_statuses': all_statuses,
        'all_drivers': all_drivers,
        'status_filter': status_filter,
        'driver_filter': driver_filter,
        'search_query': search_query,
    })
@login_required
def admin_manage(request):
    profile, _ = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')

    # Handle bulk deletions
    if request.method == 'POST':
        user_ids = request.POST.getlist('delete_users')
        pickup_ids = request.POST.getlist('delete_pickups')
        deleted_users = 0
        deleted_pickups = 0
        if user_ids:
            # Delete Users by id (cascades to Profiles due to FK)
            from django.contrib.auth import get_user_model
            UserModel = get_user_model()
            qs = UserModel.objects.filter(id__in=user_ids)
            deleted_users = qs.count()
            qs.delete()
        if pickup_ids:
            qs = PickupRequest.objects.filter(id__in=pickup_ids)
            deleted_pickups = qs.count()
            qs.delete()
        if deleted_users:
            messages.success(request, f"Deleted {deleted_users} user(s)")
        if deleted_pickups:
            messages.success(request, f"Deleted {deleted_pickups} pickup request(s)")
        return redirect('pickup:admin_manage')
    
    # Separate citizens and drivers for better organization
    citizens = Profile.objects.filter(role='citizen').select_related('user').order_by('user__username')
    drivers = Profile.objects.filter(role='driver').select_related('user').order_by('user__username')
    pickups = PickupRequest.objects.select_related('citizen', 'driver').all().order_by('-created_at')
    
    return render(request, 'pickup/admin_manage.html', {
        'citizens': citizens, 
        'drivers': drivers, 
        'pickups': pickups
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
        pickup.address = request.POST.get('address')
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
            return redirect('pickup:admin_dashboard')
    return redirect('pickup:login')


def public_homepage(request):
    context = {
        'title': 'SmartWaste',
        'tagline': 'Smarter, cleaner cities with data‑driven waste management',
        'hero_image_url': 'https://images.unsplash.com/photo-1542831371-29b0f74f9713?q=80&w=1600&auto=format&fit=crop',
    }
    return render(request, 'pickup/homepage.html', context)


def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            messages.success(request, 'Logged in successfully')
            return redirect('pickup:home')
        else:
            messages.error(request, 'Invalid credentials')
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
            Profile.objects.create(user=user, role=role)  # Create Profile for the user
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
    is_subscribed = Payment.objects.filter(citizen=request.user, month__gte=month_start, status='success').exists()
    requests = PickupRequest.objects.filter(citizen=request.user).order_by('-created_at')
    return render(request, 'pickup/citizen_dashboard.html', {'requests': requests, 'is_subscribed': is_subscribed})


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
            pr.save()
            messages.success(request, 'Pickup requested successfully')
            return redirect('pickup:citizen_dashboard')
    else:
        form = PickupRequestForm()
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
    pickups = PickupRequest.objects.filter(driver=request.user).order_by('-created_at')
    return render(request, 'pickup/driver_dashboard.html', {'pickups': pickups})


@login_required
def admin_dashboard(request):
    profile, created = Profile.objects.get_or_create(user=request.user, defaults={'role': 'admin'})
    if profile.role != 'admin':
        messages.error(request, 'Access denied')
        return redirect('pickup:home')
    drivers = Profile.objects.filter(role='driver').select_related('user')
    return render(request, 'pickup/admin_dashboard.html', {'drivers': drivers})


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
