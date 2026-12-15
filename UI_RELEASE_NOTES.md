# VSMS Luxury UI Release (v3)

## What is new
- **5 luxury themes**: Obsidian Gold, Royal Sapphire, Emerald Estate, Imperial Violet, Copper Sunset
- **Light / Dark mode** for every theme (saved per device, no flash on load, follows system on first visit)
- Theme picker: palette icon in the top bar (or bottom-right corner on Login/Register/Landing)
- Redesigned: Landing, Login, Register, Admin + Customer dashboards, all tables, forms, booking, payments,
  receipts, profile, settings, chatbot, reports, analytics, error pages
- Premium sidebar with SVG icons, glass top bar, account menu, mobile drawer + bottom navigation
- Pure-SVG charts (revenue, status donut, service demand, daily trend) – no internet needed
- Fonts (Inter + Playfair Display) and icons are bundled locally: the app works fully offline
- Animations: page rise, count-up numbers, scroll reveal (respects "reduce motion")

## Safe by design
- Database (`vsms.db`), Razorpay, Email/SMS notifications, PDF receipts, security and licence logic are unchanged.
- Only backend edit: `admin_dashboard()` in app.py passes 3 extra read-only chart queries to the template.

## Files
- `static/css/vsms.css` – whole design system (replaces style.css / chatbot.css)
- `static/js/app.js`, `static/js/charts.js` – theme, menus, charts
- `templates/base.html`, `_appearance.html`, `_sprite.html` – layout, theme picker, icons
- `test_all_pages.py` – opens every page as admin and customer (isolated temp DB)

## v4 – High-luxury polish
- Intro splash screen (once per browser session), film-grain texture, glass cards with cursor spotlight
- Gold-foil headings with ornament dividers, shimmer buttons, gold-ringed avatars
- Dashboard hero banners with time-based greeting
- Landing page: live theme showcase (try themes + light/dark instantly), marquee, ambient glow

## v5 — Luxury on every page
- Every menu page (admin + customer) now has a premium banner header with a gold icon medallion and eyebrow label.
- Luxury empty states, gold diamond card ornaments, serif table names.
- Receipt redesigned as a certificate (gold frame, watermark, serif totals); print stays clean.
- Login/Register: glass feature cards and floating security badge.
- Backend, database, Razorpay, email, PDF and notifications untouched.
