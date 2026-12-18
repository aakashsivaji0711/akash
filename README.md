# Sri Ganapathy Pottery — Flask Store

A starter e-commerce website for Sri Ganapathy Pottery with a customer storefront, customer accounts, cart, checkout, COD, UPI intent link, WhatsApp ordering, Google Maps embed, and a separate hidden admin route.

## 1. Requirements
- Windows 10/11
- Python 3.10 or newer
- VS Code

## 2. Open and install
Open this folder in VS Code. In Terminal:

```powershell
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env`. Edit the admin username/password and secret key before using the site. Example local values are provided in `.env.example`; change them immediately.

## 3. Run
```powershell
python app.py
```
Open `http://127.0.0.1:5000`.

## 4. Admin
The default private route is `/sgp-private-control` (configured by `ADMIN_PATH` in `.env`).
Sign in with `ADMIN_USERNAME` and `ADMIN_PASSWORD` from `.env`.
After login, the dashboard is at `/owner/dashboard`.

Do not publish the admin URL or credentials. A hidden URL is not a substitute for strong authentication. Use a long unique password, HTTPS, and change the default `ADMIN_PATH` before deployment. For production, use a password hash in `ADMIN_PASSWORD_HASH` rather than storing a plain password in `.env`; generate a hash with:

```powershell
python -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('YourStrongPasswordHere'))"
```
Then set `ADMIN_PASSWORD_HASH=...` and remove `ADMIN_PASSWORD` from `.env`.

## 5. Add products
Open the private admin route, log in, choose **Add / manage products**, and enter name, category, description, price, stock and an optional JPG/PNG/WEBP image (max 5 MB). Product photos are saved in `static/uploads`.

## 6. Payments — important
- COD is available.
- WhatsApp ordering opens a pre-filled WhatsApp chat after creating an order.
- UPI opens a UPI payment intent if `UPI_ID` is configured in `.env`. This starter does **not** verify UPI payment automatically. The owner must verify payment manually.
- For automatic online payment confirmation, integrate a payment gateway such as Razorpay using your own merchant account and server-side signature verification. Do not put secret API keys in frontend JavaScript.

## 7. Shop details
- Phone/WhatsApp: 09843848787
- Address: Auroville Rd, near Pichandikulam Bridge, Auroville, Kuilapalayam, Bommayapalayam, Tamil Nadu 605101
- Google Maps section uses an address-based map embed. Verify the pin and replace the map URL with the exact Google Maps share/embed link from the shop listing if needed.

## 8. Before deployment
- Change `SECRET_KEY`, admin credentials and `ADMIN_PATH`.
- Use HTTPS and a production database (PostgreSQL recommended).
- Configure persistent storage for uploaded product photos.
- Set `FLASK_DEBUG=False`.
- Add CSRF protection, rate limiting, email/OTP verification, backups and gateway webhook verification before accepting real customer payments at scale.
- Do not commit `.env`, database files or private credentials to GitHub.
