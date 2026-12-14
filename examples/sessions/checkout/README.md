# Checkout practice

A customer applies a $5 coupon to a $30 order. The reply never arrives, so the app sends the same request again. This time the customer sees the updated cart. It should show $25 and one use of the coupon. A different coupon can still apply.

The inputs are valid and amounts are nonnegative integer cents. Each cart has its own list of case-sensitive coupon IDs. The example models successive requests in memory. It does not simulate a database, simultaneous writes or a payment system.

Use Node.js 20 or later. No package installation is needed.

```sh
node coupon.test.mjs
```

Start in a disposable practice folder. Both initial tests pass. Add a case that distinguishes the current behavior from the requested one before fixing it.
