# Checkout practice

A customer applies a $5 coupon to a $30 order. The app loses the reply and sends the same request again. The second call gets the updated cart. Its total should stay at $25, with the coupon listed once. Different coupons can still be applied.

The inputs are valid and amounts are nonnegative integer cents. Each cart has its own list of case-sensitive coupon IDs. The example models successive requests in memory. It does not simulate a database, simultaneous writes or a payment system.

Use Node.js 20 or later. No package installation is needed.

```sh
node coupon.test.mjs
```

Start in a disposable practice folder. Both initial tests pass. Add a case that distinguishes the current behavior from the requested one before fixing it.
