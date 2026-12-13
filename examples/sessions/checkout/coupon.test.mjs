import assert from 'node:assert/strict'
import test from 'node:test'
import { applyCoupon } from './coupon.mjs'

test('a first coupon lowers the total and leaves the input intact', () => {
  const cart = Object.freeze({ totalCents: 3000, couponIds: Object.freeze([]) })
  const changed = applyCoupon(cart, { id: 'welcome', cents: 500 })
  assert.deepEqual(changed, { totalCents: 2500, couponIds: ['welcome'] })
})

test('a different coupon can apply without making the total negative', () => {
  const cart = { totalCents: 2500, couponIds: ['welcome'] }
  const changed = applyCoupon(cart, { id: 'gift', cents: 3000 })
  assert.deepEqual(changed, { totalCents: 0, couponIds: ['welcome', 'gift'] })
})
