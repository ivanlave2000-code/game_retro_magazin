from .cart import SessionCart


def cart_state(request):
    cart = SessionCart(request)
    return {
        'cart': cart,
        'cart_count': len(cart),
        'cart_total': cart.total_price,
    }