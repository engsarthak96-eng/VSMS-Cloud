# VSMS Workshop Installation Security

This version adds server-side workshop installation binding. The first installation automatically receives a VSMS license key and a recovery code. Administrator access is bound to the machine running the Flask server using a server-side machine identity hash.

Customers can still access the same workshop server from mobile phones/laptops because device verification is performed on the server, not on customer browsers.

If the admin computer is replaced, the Installation Recovery Code can be entered at administrator sign-in to re-bind the installation to the authorized replacement computer. Keep the recovery code private.

This is an installation-level protection mechanism, not a cloud SaaS licensing service.
