from django.urls import path
from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_view, name="profile"),
    path("cart/", views.cart_view, name="cart_view"),
    path("cart/add/<int:game_id>/", views.add_to_cart, name="add_to_cart"),
    path("cart/action/<int:game_id>/", views.add_to_cart, name="cart_action"),
    path("cart/remove/<int:game_id>/", views.remove_from_cart, name="remove_from_cart"),
    path("checkout/", views.checkout_view, name="checkout_view"),
    path("checkout/promo/apply/", views.checkout_apply_promo, name="checkout_apply_promo"),
    path("checkout/promo/clear/", views.checkout_clear_promo, name="checkout_clear_promo"),
    path("game/<int:game_id>/review/", views.add_review, name="add_review"),
    path("game/<int:game_id>/", views.game_detail, name="game_detail"),
    path("wishlist/", views.wishlist_view, name="wishlist_view"),
    path("wishlist/toggle/<int:game_id>/", views.toggle_wishlist, name="toggle_wishlist"),
    path("wishlist/remove/<int:game_id>/", views.remove_from_wishlist, name="remove_from_wishlist"),
    path("panel/", views.admin_panel_view, name="admin_panel"),
]
