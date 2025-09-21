from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    # User Authentication and General Views
    path('', views.user_login, name='user_login'), # <-- The default URL is now the login page
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='user_login_named'), # <-- Rename the old path if needed
    path('logout/', auth_views.LogoutView.as_view(template_name='canteen/logged_out.html', next_page='user_login'), name='logout'),

    # Cart & Order Management
    path('add_to_cart/<int:item_id>/', views.add_to_cart, name='add_to_cart'),
    path('remove_from_cart/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('clear_cart/', views.clear_cart, name='clear_cart'),
    path('place-order/', views.place_order, name='place_order'),

    # Staff-Specific Views
    path('order-report/', views.order_report, name='order_report'),
    
    # Add a new path for the menu_list if you want to keep it accessible
    path('menu/', views.menu_list, name='menu_list'),
]