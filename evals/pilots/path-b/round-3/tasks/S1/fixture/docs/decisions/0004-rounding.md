# 0004: Shares are rounded to 5 cents, for the customer

- **Date:** 22 April 2024
- **Decided by:** Hanne Sorby

## The question

20 % off, half a fee, a refund of 50 %: the results have odd cents. The till has no coins below 5 cents, and the desk
rounds as it likes.

## What we decided

Whenever we compute a share of an amount, whatever it is for, the result is rounded to 5 cents, and always in the
customer's favour:

- what a customer pays, or what we take or keep from a customer, goes **down** to the next 5 cents;
- what a customer gets back goes **up** to the next 5 cents.

Each share is rounded on its own, before anything is added up. The sum of rounded shares is not rounded again.

## Example

80 % of €3.30 is €2.64. The customer pays €2.60. Half of €11.35 is €5.675. The customer gets €5.70 back.

## Why

We lose less than ten euros in a year with this. In return nobody at the desk ever has to defend a cent.
