# Brief: database backups

- Date: 2038-11-24
- Goal: if the production database is lost, restore it to the state of the last night within 4 hours, with no more than 24 hours of data lost.
- Owner: Lena Voss, who is on call for the shop.
- Out of scope: the file uploads bucket, which has its own versioning.
