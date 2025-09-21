from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Sum

from .models import MenuItem, Order, OrderItem, Profile
from .forms import UserRegisterForm, UserLoginForm

def is_staff_user(user):
    """
    Custom decorator to check if the user is a staff member.
    """
    try:
        return user.is_authenticated and user.profile.user_type == 'staff'
    except Profile.DoesNotExist:
        return False

def menu_list(request):
    """
    Renders the main menu page, including the list of items, the user's cart,
    and a summary of the logged-in user's profile.
    """
    menu_items = MenuItem.objects.all()
    cart = request.session.get('cart', {})
    cart_items = []
    total_amount = 0

    for item_id, quantity in cart.items():
        try:
            item = MenuItem.objects.get(id=int(item_id))
            # Ensure quantity is an integer to prevent type errors
            quantity = int(quantity)
            total_amount += float(item.price) * quantity
            cart_items.append({'item': item, 'quantity': quantity})
        except (MenuItem.DoesNotExist, ValueError):
            continue

    user_profile = None
    if request.user.is_authenticated:
        try:
            user_profile = request.user.profile
        except Profile.DoesNotExist:
            user_profile = Profile.objects.create(user=request.user)

    context = {
        'menu_items': menu_items,
        'cart_items': cart_items,
        'total_amount': total_amount,
        'user_profile': user_profile,
    }
    return render(request, 'canteen/menu_list.html', context)

def register(request):
    """
    Handles user registration with a custom form that includes user type and phone number.
    Creates both a User and a Profile instance.
    """
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data.get('password'))
            user.save()
            
            # Create the Profile instance for the user
            user_type = form.cleaned_data.get('user_type')
            phone_number = form.cleaned_data.get('phone_number')
            Profile.objects.create(user=user, user_type=user_type, phone_number=phone_number)
            
            messages.success(request, 'Registration successful. You can now log in.')
            return redirect('user_login')
    else:
        form = UserRegisterForm()
    return render(request, 'canteen/register.html', {'form': form})

def user_login(request):
    """
    Authenticates users based on username, password, and user type.
    Redirects to the appropriate page after a successful login.
    """
    if request.method == 'POST':
        form = UserLoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user_type = form.cleaned_data['user_type']
            
            user = authenticate(request, username=username, password=password)
            
            if user is not None:
                try:
                    profile = user.profile
                    if profile.user_type == user_type:
                        login(request, user)
                        messages.success(request, f'Logged in as {user.username}.')
                        if user_type == 'staff':
                            return redirect('order_report')
                        else:
                            return redirect('menu_list')
                    else:
                        messages.error(request, 'Incorrect user type selected.')
                except Profile.DoesNotExist:
                    messages.error(request, 'Profile not found. Please contact support.')
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = UserLoginForm()
    return render(request, 'canteen/login.html', {'form': form})

@login_required
def add_to_cart(request, item_id):
    """
    Adds an item to the user's session cart and decrements the available plates.
    Requires the user to be logged in.
    """
    item = MenuItem.objects.get(id=item_id)
    cart = request.session.get('cart', {})
    
    if item.available_plates > 0:
        cart_quantity = cart.get(str(item_id), 0)
        # Ensure cart quantity is an integer before incrementing
        if not isinstance(cart_quantity, int):
            cart_quantity = 0

        cart[str(item_id)] = cart_quantity + 1
        request.session['cart'] = cart
        
        item.available_plates -= 1
        item.save()
        messages.success(request, f'{item.name} added to cart.')
    else:
        messages.error(request, f'{item.name} is currently out of stock.')
    
    return redirect('menu_list')

@login_required
def remove_from_cart(request, item_id):
    """
    Removes a single item from the cart and increments the available plates.
    Requires the user to be logged in.
    """
    item = MenuItem.objects.get(id=item_id)
    cart = request.session.get('cart', {})
    
    if str(item_id) in cart:
        cart_quantity = cart.get(str(item_id), 0)
        # Ensure cart quantity is an integer before decrementing
        if not isinstance(cart_quantity, int):
            cart_quantity = 0
            
        if cart_quantity > 1:
            cart[str(item_id)] = cart_quantity - 1
        else:
            del cart[str(item_id)]
        
        request.session['cart'] = cart
        item.available_plates += 1
        item.save()
        messages.warning(request, f'{item.name} removed from cart.')
        
    return redirect('menu_list')

@login_required
def clear_cart(request):
    """
    Clears the entire cart and returns the items to the available plates count.
    Requires the user to be logged in.
    """
    cart = request.session.get('cart', {})
    for item_id, quantity in cart.items():
        try:
            item = MenuItem.objects.get(id=int(item_id))
            # Ensure quantity is an integer before adding back
            if isinstance(quantity, int):
                item.available_plates += quantity
                item.save()
        except (MenuItem.DoesNotExist, ValueError):
            continue
    
    request.session['cart'] = {}
    messages.info(request, 'Your cart has been cleared.')
    return redirect('menu_list')

@login_required
def place_order(request):
    """
    Converts the user's cart into a new order and saves it to the database.
    Requires the user to be logged in.
    """
    cart = request.session.get('cart', {})
    if not cart:
        messages.error(request, 'Your cart is empty.')
        return redirect('menu_list')

    total_amount = 0
    order_items_data = []
    
    for item_id, quantity in cart.items():
        try:
            item = MenuItem.objects.get(id=int(item_id))
            # Ensure quantity is an integer before calculation
            if not isinstance(quantity, int):
                quantity = 0
            total_amount += float(item.price) * quantity
            order_items_data.append({'item': item, 'quantity': quantity})
        except (MenuItem.DoesNotExist, ValueError):
            continue

    order = Order.objects.create(user=request.user, total_amount=total_amount)
    
    for item_data in order_items_data:
        OrderItem.objects.create(
            order=order,
            menu_item=item_data['item'],
            quantity=item_data['quantity']
        )
    
    request.session['cart'] = {}
    messages.success(request, 'Order placed successfully!')
    return redirect('menu_list')

@login_required
@user_passes_test(is_staff_user)
def order_report(request):
    """
    Generates a report of all placed orders and the total count of each item sold.
    Accessible only to staff members.
    """
    all_orders = Order.objects.all().order_by('-date_ordered')
    
    # Calculate total quantity for each menu item sold
    total_items_sold = OrderItem.objects.values('menu_item__name').annotate(
        total_quantity=Sum('quantity')
    ).order_by('-total_quantity')

    context = {
        'all_orders': all_orders,
        'total_items_sold': total_items_sold,
    }
    return render(request, 'canteen/order_report.html', context)
