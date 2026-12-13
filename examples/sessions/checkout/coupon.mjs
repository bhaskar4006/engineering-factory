// Each request receives the latest cart. Monetary values are nonnegative integer cents.
// A retry must preserve the cart. A different coupon can still apply.
export function applyCoupon(cart, coupon) {
  return {
    ...cart,
    totalCents: Math.max(0, cart.totalCents - coupon.cents),
    couponIds: [...cart.couponIds, coupon.id]
  }
}
