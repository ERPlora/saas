<!-- generated from WORKBOOK.md sha256:0d34c7891a17a8586324495659d2dabf8c530f973404e923eba6bef2424a7988 -->

## What it is for and who it is for

A business is where the work happens: its till, its calendar and its data, with its own web address
(`<nombre>.erplora.com`). An erplora.com account creates its businesses, sees them in a list and enters them
without typing the password again. Every business is born on the Free plan, without a card; the plan is changed
afterwards.

- Each account has one free business; to create another, the first one moves to a paid plan first.
- A business just created takes a few seconds to be ready: meanwhile it shows "Preparing" and, if the person has
  just created it, it is entered by itself as soon as it is ready.
- The installed app (Windows and Android) starts on the same entrance screen as erplora.com and, when it opens a
  business, stays linked to it to use the printer, the drawer and the rest of the hardware.

Who uses it:

- **Anyone with an account** creates their business and enters the businesses they are a member of.
- **The owner** sees the list of their businesses, changes its web address, deletes it, recovers a deleted one and
  changes its plan; with the **administrators**, they change its name, its language and its time zone.
- **The owner** and the **administrators** invite the people of the business, change their role and remove them;
  only the owner hands out the administrator role and transfers the ownership. A **manager**, an **employee** or the
  **accountant** only open the business; the accountant is the accountancy firm that keeps the books, only reads and
  takes no place of the plan.
- **ERPlora's staff** keep the plans, the sectors and the business types from the admin and, from there, send a
  business again what it did not receive and look up who has access to each business.
- The **system** sends each business, after every change and every night, its plan with its caps, its paid apps,
  its people and its status; the business works with that copy and does not ask erplora.com on every sale.

## Reference adopted

- **Shopify and Square**: creating the shop asks only for the name and the country, with the address proposed while
  typing; the shop is born on a trial or free plan and the plan is chosen afterwards
  (https://help.shopify.com/en/manual/intro-to-shopify/initial-setup/sign-up).
- **Vercel and Netlify**: a list of projects with their status ("Building", "Ready", "Error") that changes by
  itself, and the waiting screen that goes in by itself as soon as it is ready (https://vercel.com/docs/deployments).
- **Odoo and Toast**: a single sign-in for several businesses, with the last one used on top and the choice of
  where to work (https://www.odoo.com/documentation/18.0/applications/general/users.html).
- **Stripe**: the plans and their prices are kept by the staff in a panel of their own, with the name and the
  description in each language of sale (https://docs.stripe.com/products-prices/manage-prices).
- **Slack, Squarespace and Odoo**: the owner changes the space's own address in its settings; the old one stops
  serving (https://slack.com/help/articles/201719807).
- **Shopify, Square Online, Toast, Lightspeed, Odoo, Fresha and Vagaro**: the own domain is connected to the shop's
  public website, not to the point of sale, on paid plans and with the certificate set up by itself
  (https://squareup.com/help/article/6916, https://support.toasttab.com/en/article/Toast-Online-Ordering-Pro-Domains,
  https://www.fresha.com/help-center/knowledge-base/online-presence/109902-manage-your-domains).
- **Shopify and Stripe**: a shop's rights travel in a notice after each change and the app keeps its local copy; it
  does not ask on every use (https://shopify.dev/docs/apps/build/webhooks, https://docs.stripe.com/billing/entitlements).
- **Shopify, Square and Toast**: the owner gives their staff access with a role, and each role brings its
  permissions; the access is changed and removed from the same place, and whoever only works with a PIN at the till
  is managed inside the point of sale (https://help.shopify.com/en/manual/your-account/staff-accounts).

## Before you start

- One signs in at erplora.com. In development, the panel is on port 8001 and every email stays in the local mail
  folder instead of being sent.
- For a business to go from "Preparing" to "Active", the businesses' service has to be running: it is the one
  that reports it ready.

## Screens

### Entrance (erplora.com and the installed app)
The centred card of erplora.com, the same one the installed app opens when it starts. Without a session, the form
to sign in or create the account. With a session and no businesses, "Create your business" with the sign-up form;
with one business, "Hello, …" with the "Open …" icon and "Go to the panel"; with several, "Where are you working today?"
with the last opened on top. A pending invitation shows above; with several, one notice says how many there are ("You have
2 invitations") and names every business, and "See the invitations" leads to "You have been invited".

### Create business
The sign-up form: "Business name", "Country" (suggested by the browser's language), "Business type (optional)", which
is searched by typing ("Type to search"), with "I don't know yet" first in its list and the types in alphabetical order
of the person's language, and "We'll suggest a template on your business's Home; the type helps us choose it. You can leave it blank." and, under the name, "Your address will be …". On the Entrance it is in the "Create your business"
card; in **Businesses**, in the "Create business" dialog, under "What is your business called?".

### Preparing
The running bar and three steps: "Business created", "Setting up your business" (or "Setting up your business: …", with the type picked)
and "It opens by itself when it finishes" on the Entrance or "Ready to open" in the dialog. While ERPlora's staff keeps the platform frozen for a database upgrade, the notice "Provisioning paused for maintenance: your business will be ready in a few minutes." explains the wait, with the "Check now" icon, and "It usually takes a few seconds." is not shown; the notice clears by itself after the lift (and the sentence comes back) or when the business is ready. If the check cannot run, another notice says so and offers a retry.

### Businesses
The panel's home: the list of the account's businesses with "Business", "Web address", "Status", "Plan", "Role"
and "Last used", the search box, the "Download" icon (Excel, PDF or CSV), the "+" "Create business" and, per row, the icons "Open", "Manage" and "Recover". On the phone
it is the same table: each row keeps the name and its icons, and the columns that do not fit, the web address first and
the status last, show when the row is opened with its arrow. Above, the invitations and the ownership offers. An unpaid invoice is not on the list: it is
announced in the bell of the top bar (BILLING-F16).

### Business summary
Each business's page opens on its Summary: the plan (with "Upgrade plan" or "Change plan"), the usage and the "On
your devices" card with the business's web address, "Copy address" and the apps for Windows and Android.

### Your business is being prepared
The page the address of a business still being prepared shows: "Your business is being prepared" and "It takes a
few seconds. This page refreshes by itself.".

### Business settings
Each business's "Settings" tab. "General": "Business name", "Country" (only text once ready), "Time zone",
"Business language" and "Web address" with its copy button and, for the owner, the "Change address" icon; "Save changes"
is enabled when something changes. Below, "Own domain": on a plan that includes it, the owner types "Your domain"
and presses "Connect domain"; with a domain, its state, where it is stuck, the two CNAME records ("1. Validation
record" and "2. Record that points to ERPlora", each with "Copy the name" and "Copy the value"), the hourly check and
the "Remove domain" icon. A plan that does not include it says "The … plan does not include an own domain" and "The … plan
includes it" with "See plans";
an administrator sees it without being able to change it. Last, the "Danger zone" with the "Delete business" icon.

### Change the web address
The dialog of "Change address": "New address", under it "Your business will open at:" with the address it will
give and what happens next; "Change address" is enabled when it differs from the current one.

### admin › Businesses › Plans
Each plan's form for the staff, in their language: the texts in English and in Spanish, the price, what it includes,
its limits and its Stripe prices. On saving a change to what the plan gives, the notice "… businesses on this plan get
the change within 15 minutes.".

### admin › Businesses › Sectors and Business types
The two lists of the sign-up's taxonomy for the staff, with search and filters, and the form of each one: the code,
the name and the description in English and in Spanish, the icon, the colour, the order and whether it is active; on
a business type, also its name in a sentence in both languages, its sector and its template ("Vertical").

### Members
The "Members" tab of each business, for the owner and the administrators: the "Team" table with "Name" (one's own
row marked "You"), "Email", "Role", "Status" and "Last access", the owner first, with the "Download" icon (Excel,
PDF or CSV) in its toolbar; per row, only what the person may
do with it: a member, "Change role" and "Remove"; an invitation, "Resend" and "Cancel invitation"; and in the row's
menu, the rest ("Transfer ownership" and, on an invitation, "Change role"). Below, the places of the plan and "What can each one do?"; above, the ownership offered and waiting for an answer,
with "Withdraw the offer". On a phone it is the same table: each row keeps the name and its actions, and the columns
that do not fit, the email first and the status last, show when the row is opened with its arrow.

### Invite
The "Invite to …" dialog: "Email", "Role" and "Message (optional)", with "We send an email with the link. The
invitation lasts 7 days." and the places left; "Send invitation" is enabled with an address.

### You have been invited
The centred card of the invitations waiting for an answer: "Someone gave you access to their business. Accept to
enter.", one card per business with "… invites you · …" and the icons "Accept and enter" (✓) and "Decline" (✕), and at the foot "The
owner or an admin of the business can take this access away.". In **Businesses** and in the Entrance the same
invitations show above the list.

### Transfer the ownership
The "Transfer …" dialog: to whom it is offered, that they have 7 days to accept it, that a paid plan stays until the
end of the period already paid and then the new owner pays it with their card, and the business's name typed to
confirm. Whoever receives it sees "… offers you …" in
**Businesses**, with the icons "Accept the ownership" (✓) and "Decline" (✕).

### admin › Businesses › Members
The list of accesses for the staff: business, person, role, when they were invited, when they accepted and their
last access, with a search by business or by email and a filter by role; it is only looked up.

## States of each screen

| State | What the person sees |
|---|---|
| Loading | The list and the Entrance show their skeleton; "Create my business" is switched off while the request runs. |
| Empty | Without businesses, the list and the Entrance are the "Create your first business" form ("Free and no card: just the name and the country."). A search without results: "Nothing matches the search" with "Show all". |
| Error | "We could not load your businesses" with "Retry"; a business that could not be prepared: "Not prepared" and "We could not prepare it. We keep retrying; if it keeps failing, contact us.". |
| Preparing | The row says "Preparing" and "Ready in a few seconds"; "Open" waits until the business is ready. |
| Offline | "Reconnecting… what you see may be a few seconds old." while the live connection comes back. |
| No permission | A business of another account does not exist for that person: it is neither listed nor opened, and its address says "We could not find this business", without "Retry". A manager, an employee or the accountant who reaches the page of their business sees "You do not have permission to manage this business". |

## Flows

| ID | Flow | Status |
|---|---|---|
| HUBS-F01 | Create the free business with a single question | done |
| HUBS-F02 | Create the free business from the installed app | done |
| HUBS-F03 | Take out a paid business | done |
| HUBS-F04 | Wait for the business to be ready and go in by itself | done |
| HUBS-F05 | Keep the plans in the admin | done |
| HUBS-F06 | See "your business is being prepared" | done |
| HUBS-F07 | Mark the business as ready | done |
| HUBS-F08 | Retry what the business did not receive | done |
| HUBS-F09 | See the list of businesses | done |
| HUBS-F10 | See the panel's home | done |
| HUBS-F11 | Enter a business from erplora.com | done |
| HUBS-F12 | Choose the business in the installed app | done |
| HUBS-F13 | Open the business on another device | done |
| HUBS-F14 | See the businesses through the API | done |
| HUBS-F15 | Change the name, the language and the time zone of the business | done |
| HUBS-F16 | Change the web address of the business | done |
| HUBS-F17 | Connect an own domain to the business's website | done |
| HUBS-F18 | Delete a business | done |
| HUBS-F19 | Recover a deleted business | done |
| HUBS-F20 | Warn and close a business suspended for an unpaid plan | done |
| HUBS-F21 | See the status and the usage of a business | done |
| HUBS-F22 | Collect every night the usage of each business | done |
| HUBS-F23 | ERPlora's staff acting on a business from the admin | done |
| HUBS-F24 | Invite a person to a business | done |
| HUBS-F25 | Accept or decline an invitation to a business | done |
| HUBS-F26 | Change the role of a person in a business | done |
| HUBS-F27 | Remove a person from a business | done |
| HUBS-F28 | Transfer the ownership of a business | done |
| HUBS-F29 | See the people of a business | done |
| HUBS-F30 | Look up the accesses of the people in the admin | done |
| HUBS-F31 | Send each business its plan, its apps and its people | done |
| HUBS-F32 | Apply the plan's caps on people and devices | done |
| HUBS-F33 | Give the business the assistant messages of its plan | done |
| HUBS-F34 | Tell the business which paid apps it may use and why | done |
| HUBS-F35 | Recognise the businesses' service when it calls erplora.com | done |
| HUBS-F36 | Keep the sectors and the business types in the admin | done |
| HUBS-F37 | Read the sectors and the business types | done |
| HUBS-F38 | Enter as support the app of a business that allows it | done |
| HUBS-F39 | Add ERPlora's own business and manage its people | done |
| HUBS-F40 | Download a list of the panel in Excel, PDF or CSV | done |
| HUBS-F41 | Give the business the agent replies of its plan | partial |

### HUBS-F01 Create the free business with a single question
Status: done
Actor: anyone with an account
Screen: Entrance › Create business
Steps:
1. After creating the account and signing in without any business, the Entrance shows "Create your business" ("Free and no card: just the name and the country.").
2. They type the "Business name"; underneath appears "Your address will be …" with the address the name proposes. The "Country" comes suggested by the browser's language. In the "Business type (optional)" they type part of the name ("hair") and the list keeps the types that contain it; without typing, the list shows "I don't know yet" first and the types in alphabetical order of their language. They can leave it empty or choose "I don't know yet"; underneath it says the business's Home will suggest a template and that the type helps choose it.
3. They press "Create my business": "Business created: …" shows and the card moves to **Preparing** (HUBS-F04).
In: the name, the country (one of the 27 of the European Union where ERPlora sells) and, if the person knows it, the business type; the account's session.
Out: the business on the Free plan (without a card and without a trial), in the account's language (ACCOUNTS-F22), with the person as owner, its address taken from the name (if it is taken it is numbered, `bar-manolo-2`; a reserved word is completed by itself) and who pays, with the business's country. The businesses' service receives the sign-up as soon as it is saved and, with the business type, its template: "Restaurant" for restaurants, bars and cafés; "Hair salon" for hair salons and barbershops; "Invoicing" (Customers, Taxes and Invoicing, without the till) for service companies: accounting firms, consultancies, IT services, law firms, marketing agencies, construction companies, home services, installers, maintenance, cleaning, property management and real estate agencies; "Distribution" (Sales orders, Customers, Price Lists, Inventory, Invoicing and Taxes, without the till) for wholesale distributors. The business is born with every app off: its Home proposes starting with a template, its type's first if there is one (BASE-F38), or turning them on one by one. Records `hubs.business.created`.
If it fails: without a name, "Write the name of your business." and nothing is sent; a country outside the list, the error on the field. If the account already has its free business, it does not create another: the dialog says "You already have a free business" and offers "Change the plan of …"; asked of the panel's assistant, it shows no card and says to change the plan of the business it already has (ASSISTANT-F25). Without the Free plan available, "Businesses cannot be created right now. Try again in a few minutes.". An account of ERPlora's staff does not create businesses. Two presses in a row create a single one.
Involved: accounts (the account and the Entrance), the business (receives its sign-up; BASE-F38: proposes the template on its Home), the panel's assistant (ASSISTANT-F25)

### HUBS-F02 Create the free business from the installed app
Status: done
Actor: anyone with an account
Screen: Entrance (in the installed app) › Create business
Steps:
1. The freshly installed app starts on the Entrance of erplora.com; without a session, the person signs in or creates their account right there.
2. Without any business, the Entrance shows "Create your business" with the same form as HUBS-F01 (name, country and optional type, with the address proposed while typing).
3. They press "Create my business": the card moves to **Preparing** and, when the business is ready, the app goes into it by itself and stays linked to that business (HUBS-F12).
In: the same as HUBS-F01.
Out: the same as HUBS-F01, with the country and the business type the person chooses.
If it fails: the same notices as HUBS-F01. Inside the app nothing is sold: to change the plan it says "To change your plan or add modules, go to erplora.com in your browser.".
Involved: accounts (the Entrance), the installed app (starts on the Entrance and links to the business)

### HUBS-F03 Take out a paid business
Status: done
Actor: owner, integration
Screen: Businesses › Create business, Business summary, Store
Steps:
1. In **Businesses**, the "+" "Create business" opens the dialog with the form of HUBS-F01; the business is born on Free.
2. In the Business summary, the plan card offers "Upgrade plan", which opens the Store with that business chosen.
3. They choose the plan and the period and pay with Stripe's secure payment (BILLING-F07 and BILLING-F08); the business keeps working all the time and changes plan as soon as Stripe confirms it.
4. An integration does the same with the account's session: it creates the business and then starts its payment.
In: the same as HUBS-F01 and, to pay, the plan, the period, the billing details and the card.
Out: the business created as in HUBS-F01 and, on paying, its paid subscription (`hubs.subscription.changed`), with the new plan sent to the business.
If it fails: the same notices as HUBS-F01 when creating and those of BILLING-F08 when paying; if the person closes the payment, nothing is charged and the business stays on Free, working. An account's second business is created after moving the first one to a paid plan.
Involved: billing (the payment and the plan), the business (receives its plan)

### HUBS-F04 Wait for the business to be ready and go in by itself
Status: done
Actor: owner
Screen: Preparing
Steps:
1. After "Create my business", the Entrance shows "Preparing …" ("It usually takes a few seconds.", except during a maintenance pause: see "If it fails") with the bar and the three steps; in **Businesses**, the dialog shows the same and the row says "Preparing".
2. The screen updates by itself: there is no need to reload or to stay ("Go to the panel meanwhile").
3. When the business is ready, the Entrance takes the person into the business without asking for the password again; the dialog of **Businesses** says "Your business is ready" with "Go to my businesses" and the "Open business" icon.
4. The owner also gets the email "… is ready" with the link to open it and the one to its page in the panel.
In: the notice that the business is ready (HUBS-F07).
Out: the entry into the business with a one-time pass, which never travels in the address; the "is ready" email, only once.
If it fails: if the business could not be prepared, the screen says "It could not be prepared" and "We saved …, but it could not be prepared. We keep retrying; if it keeps failing, contact us.", and goes in by itself if the retry (HUBS-F08) fixes it. While ERPlora's staff keeps the platform frozen for a database upgrade, the card and the row instead say "Provisioning paused for maintenance: your business will be ready in a few minutes.", with the "Check now" icon, and neither the Entrance nor the dialog of **Businesses** says "It usually takes a few seconds." until it lifts; this is a pause, never a preparation failure, and it clears by itself after the lift or when the business is ready. If the check cannot run, an error says so and can be retried. With several businesses it goes into none by itself: the person chooses.
Involved: accounts (the jump into the business), the business (reports it is ready)

### HUBS-F05 Keep the plans in the admin
Status: done
Actor: ERPlora's staff
Screen: admin › Businesses › Plans
Steps:
1. The staff open the list of plans, search by identifier or name and filter by "active", "only as an upgrade" or "internal".
2. In a plan's form they write its name, its description, the lines of its card and its badge in English and in Spanish, its monthly and annual price, what it includes (module level, support, own domain, businesses, devices and people), the limits of its database, the assistant messages per month, the agent replies per month and its Stripe prices.
3. They save: the customer sees the texts in their language (English when the Spanish is missing) in the Store and on the pricing web page.
In: what the staff type.
Out: the plan, with each text in English and in Spanish. Free is offered at sign-up and without a trial; Pro, Enterprise and Max only as an upgrade; an internal plan is only offered to the business the staff mark in the admin (HUBS-F23).
If it fails: a price Stripe refuses is not saved and the plan stays as it was; without Stripe, it is saved and warns that it was not checked. An account without the staff mark does not get into the admin.
Involved: billing (the prices in Stripe, BILLING-F28), public (the pricing web page)

### HUBS-F06 See "your business is being prepared"
Status: done
Actor: anyone
Screen: Your business is being prepared
Steps:
1. Whoever opens the address of a business still being prepared sees "Your business is being prepared" and "It takes a few seconds. This page refreshes by itself.".
2. The page looks again every few seconds and, as soon as the business is ready, shows the business (or its entrance, without a session).
In: the business's address.
Out: nothing; the page does not change the business.
If it fails: an address that belongs to no business says it does not exist; that of a deleted business says it is no longer there, with the way back to erplora.com.
Involved: the business (serves the page)

### HUBS-F07 Mark the business as ready
Status: done
Actor: system
Screen: none
Steps:
1. When the business finishes being prepared, it tells erplora.com with a signed call.
2. erplora.com moves it from "Preparing" to "Active", notes the time and its owner's screens change by themselves.
3. The owner gets the email "… is ready", only once.
In: the business's signed notice.
Out: the active business and the time it became ready; `hubs.business.ready`; the email, after saving.
If it fails: a notice without a valid signature, of another business or of an unknown business is refused and changes nothing. A business that was deleted or suspended meanwhile stays as it was and is not announced. If the notice does not arrive, the next pass of HUBS-F08 asks the business about a sign-up that has been more than 2 minutes without it.
Involved: the business (sends the notice)

### HUBS-F08 Retry what the business did not receive
Status: done
Actor: system
Screen: none
Steps:
1. Every 15 minutes, erplora.com looks for what the businesses' service has not received yet: a sign-up, a deletion, a recovery or the latest state of a business.
2. It sends it again and, for a sign-up that has been more than 2 minutes without the "ready" notice, it asks how it is going: if it is already ready, it marks it ready; if the service does not know it, it sends it again. If the platform is frozen, it saves that real pause and publishes it in the list and the page; after the lift it clears it, without changing the business snapshot's version.
3. It notes in the log how much it delivered, how much stayed pending and how much the business refused. "Check now" in HUBS-F04 runs this same query and recovery immediately.
In: the businesses with something pending.
Out: what was delivered, marked as delivered; what fails stays pending for the next pass.
If it fails: a business that fails does not stop the pass; the pass ends with an error if something stayed pending, unreachable or refused, and that error raises an alarm. Two passes at once do not step on each other: the second leaves without doing anything.
Involved: the business (receives what was pending)

### HUBS-F09 See the list of businesses
Status: done
Actor: owner, administrator, manager, employee, accountant
Screen: Businesses
Steps:
1. In the menu, "Businesses" opens the list of the account's businesses, the last opened first; the old addresses of the businesses panel lead here.
2. Each row shows the business (a link to its page), its web address, its "Status" ("Active", "Preparing", "Payment due", "Suspended", "Being deleted"), with the reason and the date when it matters ("Deleted. You can recover it until …"; an active business with a maintenance scheduled for its night, "Scheduled maintenance: the business will be unavailable while it lasts, from …", with the day and the hour in the business's time zone), its "Plan", the person's "Role" and its "Last used".
3. They search by name or web address, sort by "Business", "Status" or "Last used" by tapping its header and open the row's action: "Open", "Manage" (owner and administrators) or "Recover" (the owner, a deleted business within its 90 days). "Download" takes the list as it is searched and sorted in Excel, PDF or CSV (HUBS-F40).
4. The list changes by itself when a business becomes ready, changes plan or people, without reloading. The notice of the scheduled maintenance arrives at most a quarter of an hour after ERPlora's team schedules it, and goes away when it starts or when they cancel it.
In: the businesses the person is a member of with the invitation accepted.
Out: nothing; the list keeps itself up to date.
If it fails: without businesses, "Create your first business" with the sign-up form; a search without results, "Nothing matches the search" with "Show all"; offline, the error with "Retry", never an empty list. A purged business no longer shows.
Involved: billing (the plan of each row and whether its payment is pending), HUBS-F40 (the download of the list)

### HUBS-F10 See the panel's home
Status: done
Actor: owner, administrator, manager, employee, accountant
Screen: Businesses
Steps:
1. From the Entrance, "Go to the panel" opens **Businesses**, the panel's home, with the menu "Businesses", "Store", "Billing" and "Account".
2. Above, they see what waits for an answer (invitations and ownership offers) and below all their businesses with their plan, their status and their last use (HUBS-F09). An unpaid invoice is announced in the bell of the top bar, on every screen of the panel (BILLING-F16).
3. Without businesses, the home is "Create your first business"; the old address of the overview leads here.
In: the account's businesses.
Out: nothing.
If it fails: the states of the list of businesses (HUBS-F09).
Involved: billing (Billing), accounts (Account)

### HUBS-F11 Enter a business from erplora.com
Status: done
Actor: owner, administrator, manager, employee, accountant
Screen: Entrance, Businesses
Steps:
1. On the Entrance (with one or several businesses) or in **Businesses**, the person presses the "Open" icon of their business ("Opening …").
2. The browser goes to the business's address, which asks erplora.com for the entry pass with the session already open, without asking for the password again.
3. They enter the business already identified; erplora.com remembers that business as the last opened and the Entrance puts it on top next time.
4. From an invitation, the "Accept and enter" icon accepts and enters the same way.
In: the person who is a member of the business and their session.
Out: the entry into the business with a one-time pass that never travels in the address; the business as the last opened (`hubs.business.opened`).
If it fails: a business being prepared, suspended or deleted does not open and the row says why; one with a payment pending still opens. A business of another account or an invitation not accepted do not open. To an account with the second sign-in step, erplora.com asks for it before giving the pass.
Involved: accounts (the entry pass), the business (opens its session)

### HUBS-F12 Choose the business in the installed app
Status: done
Actor: owner, administrator, manager, employee, accountant
Screen: Entrance (in the installed app)
Steps:
1. The app without a remembered business (or after "Change business") opens the Entrance: with one business, the "Open …" icon; with several, "Where are you working today?" with the last opened on top and each one's status.
2. The person presses the "Open" icon of the business where they want to work.
3. The app goes to the business, enters without asking for the password again and stays linked to it: from then on the printer, the drawer and the rest of the hardware answer only that business.
4. Next time the app starts directly in the remembered business.
In: the businesses the person is a member of.
Out: the same as HUBS-F11, and the app linked to that business; never to an address that is not a business of ERPlora.
If it fails: a business of another account is not found; one that does not open now (being prepared, suspended, deleted) goes back to the Entrance, which says why. Without a session, the Entrance asks to sign in and then goes back to the business. The Entrance never goes into an existing business by itself: the person always chooses.
Involved: accounts (the entry pass), the installed app (links to the business), the business

### HUBS-F13 Open the business on another device
Status: done
Actor: owner, administrator
Screen: Business summary › On your devices
Steps:
1. On the business's page, the Summary shows the "On your devices" card ("Enter from anywhere").
2. The person copies the "Web address of the business" with "Copy address" and opens it in the browser of the till, the tablet or the phone, or downloads the "App for Windows" or the "App for Android".
3. On the other device they sign in with their account as always (HUBS-F11).
In: the business's web address.
Out: nothing; the card only shares the address.
If it fails: if the browser does not allow copying, "The address could not be copied. Select it and copy it by hand.". Inside the app the downloads do not show: the card speaks of the other devices.
Involved: public (the apps' downloads)

### HUBS-F14 See the businesses through the API
Status: done
Actor: owner, integration
Screen: none
Steps:
1. With their account's session, or with an API key of that account that reads Businesses, an integration asks for the list of businesses, with the same order, search and pages as the screen.
2. It asks for the record of one of them, with its status, its plan, its people and what it may do.
In: the account's session or API key.
Out: the same data the panel shows; nothing is saved.
If it fails: without a session or a key, the request is refused; a key without permission to read Businesses too; a business of another account is not found. Keys only read: creating or changing a business needs the session.
Involved: accounts (the API keys)

### HUBS-F15 Change the name, the language and the time zone of the business
Status: done
Actor: owner, administrator
Screen: Business settings
Steps:
1. On the business's page, open "Settings": "General" shows the business as it is.
2. Change the "Business name", the "Time zone" or the "Business language" (the "Country" only changes while the business is being prepared) and press "Save changes": "Changes saved" appears. The time zones are picked by their city, in the account's language and in alphabetical order ("Canaries", "Lisbon", "Vienna").
3. The business receives the new name for its screen and its receipts, without anybody doing anything else.
In: the name, the language and the time zone; the account's session.
Out: the business with what changed, only what changed, and the business told after saving. Records `hubs.business.updated`.
If it fails: an empty name is not saved and the field says so; another country on a business already ready, "The country cannot change once the business is ready: its invoices belong to one country.". A manager or an employee do not change it, and a deleted business neither. Without a connection to the business, the change stays saved and is sent to it again (HUBS-F08). The postal address and the receipts' data are changed inside the business.
Involved: the business (receives the name, the language and the time zone)

### HUBS-F16 Change the web address of the business
Status: done
Actor: owner
Screen: Business settings › Change the web address
Steps:
1. In "Settings", next to the "Web address", the owner presses the "Change address" icon.
2. They type the "New address"; under it, "Your business will open at:" with the address it will give, and the dialog says what happens: "Your devices and erplora.com take you to the new address.", "The old address stops opening the business: links and QR codes with it stop working." and "Nobody else can take the old address while it is the last one you had.".
3. They press "Change address": "The business now opens at …" appears and the page shows the new one.
In: the new address; the owner's session.
Out: the business at its new address, which the business receives as soon as it is saved, and the way in from erplora.com and from the installed app towards it; the old one stays reserved for it. Records `hubs.business.address_changed`.
If it fails: a reserved address, "This address is reserved. Choose another one."; one another business has, "This address is taken. Choose another one."; one with a hyphen at the start or the end, a space in the middle, an ñ, accents or other symbols, or shorter than three characters, the error on the field and "Check the highlighted details." on top, which goes away as soon as it is corrected and comes back if the next try is refused. Capitals and spaces at the start or the end are not an error: "Your business will open at:" already shows the address in lowercase and without those spaces, and that is the one saved. The same address changes nothing. Only the owner changes it; a deleted business does not.
Involved: the business (receives its new address), accounts (the way in at the new address)

### HUBS-F17 Connect an own domain to the business's website
Status: done
Actor: owner
Screen: Business settings › Own domain
Steps:
1. The owner of a business on a plan that includes an own domain types theirs in "Your domain", for example www.mybusiness.com, and presses "Connect domain"; erplora.com gives them the two CNAME records to create at their provider, each with its name and its value to copy: "1. Validation record" and "2. Record that points to ERPlora".
2. First they create the validation one, which stays for good because it renews the certificate. When ACM sees it, the certificate is issued and erplora.com puts it on ERPlora's entrance.
3. With the certificate on, they create the second one, which points at the name of that business. When the hourly check sees it, the business serves its website on that domain and, if it answers well, the domain is active.
4. Every hour it looks again and the screen says when it last did; if it stops pointing right or being served three times in a row, it tells the owner by email and stops serving it. Meanwhile the screen counts the failures in a row. When the record comes back, the domain comes back by itself.
5. To remove it, they press the "Remove domain" icon and confirm it in "Remove …": it stops being served, its certificate is deleted and the name is free.
In: the owner's domain and the two records at their provider.
Out: the business's public website on its domain, with its certificate.
If it fails: what erplora.com does not accept of the name is said on the field itself ("That domain belongs to ERPlora. Write your own."). A domain that does not point to ERPlora stays inactive and the missing record is said. A root domain (mybusiness.com) is not offered, because it takes no CNAME and the entrance has no fixed IP: they connect www and redirect the root to it at their provider. While own domains are not available, no plan connects one: the card says "Own domains are not available yet.", with no form and no "See plans", and the panel's assistant answers the same, without sending anybody to change plan. A plan that does not include it does not offer it: it says "The … plan does not include an own domain" and "The … plan includes it", the first on sale that includes one and is not an upgrade plan (if that cannot be known or there is none, "Change to a plan that includes one…"), with "See plans", without a form; and moving down to one stops serving it, which comes back on moving up. With no room for more certificates, the domain waits and it is tried again every hour, and what is already active does not notice. A certificate that was refused or not validated in 72 hours has to be asked for again: the domain that is not connected comes back in the field to ask for it again with "Connect domain". If the DNS, AWS or the Hub do not answer, that is no failure and it is tried again. The app and the way into the business stay at its address on erplora.com.
Involved: website (the business's public website), the business (BASE-F110: serves the website on its domain), public (PUBLIC-F02, PUBLIC-F07: Plans and prices and the terms advertise it on the plans that include it), billing (the Store says so on those plans)

### HUBS-F18 Delete a business
Status: done
Actor: owner, integration
Screen: Business settings › Danger zone
Steps:
1. In "Settings", in the "Danger zone", the owner presses the "Delete business" icon; the dialog "Delete …" says "It stops working right now for everyone. You can recover it for 90 days; after that it is erased for good, except its fiscal documents.", "Its sales, invoices and other fiscal documents are kept for 6 years, as the law requires, in an archive nobody can change or delete." and "Its plan is cancelled now: if you recover it, it comes back on Free.".
2. They type the business's name in "Business name" and press "Delete business": "Business deleted: …. You can recover it until ….".
3. The page says "It will be erased for good on …", that once erased only its fiscal documents are kept, for 6 years, and the "Recover business" icon, the arrow back; below, "Download the data": each full copy of its data with its date, "When it was deleted" and its size, and the "Download the copy of …" icon. The owner gets the email with that date, which says the same of its fiscal documents, and "Download a full copy of its data: …", which leads to that page; when the copy is ready, another email: "The copy of the data of … is ready".
4. An integration with the account's session does the same, with the name typed; an API key does not delete.
In: the name typed again; the owner's session.
Out: the business deleted, which stops opening at once for everyone and after 90 days is erased for good, except its fiscal documents, which the business keeps for 6 years in its fiscal archive (BASE-F109); its plan goes back to Free and what Stripe was charging is cancelled in the next pass, with no final invoice; until then, Billing › Subscriptions shows it "Being deleted", with no next invoice (BILLING-F23); the business receives the deletion after saving. Records `hubs.business.deleted`.
If it fails: a name that does not match deletes nothing (case and spaces around do not matter); deleting it twice, "This business was deleted.". Only the owner deletes it and downloads its data. With no copy yet, "The copy is not ready yet. We will let you know by email when it is."; a business that never had its own database, "This business has no copy of its data.", with no notice, and its deletion email does not lead to the copy; a copy no longer kept, "This copy of the data is no longer kept."; if it cannot be downloaded now, "The copy cannot be downloaded right now. Try again in a moment.". To stop paying without deleting it, the plan is cancelled from Billing (BILLING-F13).
Involved: billing (cancels what was being charged; BILLING-F23 shows it being deleted), the business (stops opening, keeps it 90 days and then erases it, except its fiscal documents: BASE-F109)

### HUBS-F19 Recover a deleted business
Status: done
Actor: owner
Screen: Businesses, Business summary
Steps:
1. In **Businesses** (the row says until when it can be recovered) or on the deleted business's page, the owner presses the "Recover business" icon (on the row, "Recover").
2. "Business recovered: …" appears and the business opens again as it was, on the Free plan; to go back to a paid plan, it is changed in the Store (BILLING-F08).
In: the business deleted less than 90 days ago; the owner's session.
Out: the business active again (or being prepared, if it never got ready), on Free, and the business told after saving; Billing › Subscriptions stops showing it, because on Free nothing is charged for it (BILLING-F23). Records `hubs.business.restored`.
If it fails: after the 90 days, "This business was erased for good and cannot be recovered."; a business that is not deleted, "This business is not deleted.". If the account already has its free business, it does not come back: first the other one moves to a paid plan. Only the owner recovers it.
Involved: the business (opens it again)

### HUBS-F20 Warn and close a business suspended for an unpaid plan
Status: done
Actor: system
Screen: none
Steps:
1. A business whose plan could not be charged is suspended after its days of grace, and whoever pays gets the suspension email (BILLING-F16): from that moment its countdown runs.
2. Every hour, erplora.com looks at the suspended businesses. At 30 days, the owner gets "… is still suspended" with the date it will be deleted if it is not paid and the way to pay it; at 150, "Last notice: … will be deleted on …". Each notice goes out only once.
3. At 180 days, already warned for the last time, the business is deleted as its owner deletes it (HUBS-F18): 90 more days to recover it, on Free, and the deletion email, which says why.
4. If the invoice is paid meanwhile, the business works again at once and the countdown is forgotten with its notices.
In: the businesses suspended for an unpaid plan and the date they were suspended.
Out: the two notices to the owner and, at the end, the business deleted. Records `hubs.business.deleted`.
If it fails: a notice that could not leave is sent again on the next pass, and without it nothing is deleted; a business that fails does not stop the others and the pass ends with an error; a suspended business without a date is never deleted and is noted for a person to look at.
Involved: billing (suspends, tells of the suspension and runs the pass), the business (stops opening)

### HUBS-F21 See the status and the usage of a business
Status: done
Actor: owner, administrator
Screen: Business summary
Steps:
1. On the business's page, the header says its status ("Active", "Preparing", "Payment due", "Suspended" or deleted), with the notice of the maintenance scheduled for its night while it has not started (HUBS-F09), and the Summary, its plan with the devices, the apps it can have turned on at once and the people against the seats. It is what the business's own plan covers, also an internal plan that is not on sale, such as "Payment Test (internal)" (BILLING-F27).
2. The "Usage" card ("How your business is doing in ERPlora") shows the "Storage" used of its plan's space, with a warning when it nears the limit, and the people "Active yesterday" and over the "Last 30 days", with "Yesterday's data: updated every night.".
3. This card does not show each day's requests, the peak connections or the requests with no room: those are for ERPlora's team, in its admin (HUBS-F22), and for whoever runs the business, in System · Resources of its hub (BASE-F40).
4. The business's page and each of its sections have their own address, which comes back on a reload and opens from a link: "Copy link", the link icon in the top bar, copies it and says "Link copied".
In: the business and what it measured last night.
Out: nothing is saved; the page changes by itself when a new night arrives.
If it fails: a business without a plan reads "—" in the devices and the apps. Without any night measured, "No data yet. The figures arrive every night, from the first one after the business is created."; with data of a day before yesterday, "Data from …: updated every night.". A manager or an employee do not see the business's page, only "Open". If the device does not let the link be copied, "The link could not be copied.".
Involved: the business (BASE-F40: measures its usage and shows those figures to whoever runs it), billing (BILLING-F27: the internal plan the staff lets a business buy)

### HUBS-F22 Collect every night the usage of each business
Status: done
Actor: system
Screen: none
Steps:
1. Every night, erplora.com asks the businesses' service what it measured of each one the day before: the space of its files, that of its database, the people who came in that day and over the last 30, its requests that day, the peak connections and the requests with no room.
2. It keeps one day per business; if it collects a day already kept again, it replaces the figures only if they changed, and tells that business's page.
3. A day that was missed is collected later, asking for it by its date.
4. ERPlora's team sees each day in its admin, in "Daily usages": besides the above, "Requests", "Peak connections" and "Requests with no room". On erplora.com they are the admin's only: the business's panel does not show them (HUBS-F21).
5. At the end, even if the service did not answer, it deletes the days older than 400 days (about 13 months), of every business: enough stay to compare a day with the same one the year before.
In: the night's measurement, page by page.
Out: the usage of each business and day, for 400 days. Records `hubs.business.usage_collected` and, when it deletes days, `hubs.usage.pruned`.
If it fails: if the service does not answer or refuses, the pass ends with an error and alerts; a broken row does not stop the others; a business erplora.com did not sell, or ERPlora's own (HUBS-F39), is noted without an error and without keeping its usage. Two passes at once do not step on each other. A figure the service did not measure, or does not send yet, is kept without a figure and the admin says "—", never a 0. If it cannot delete the old days, what it collected stays and the pass ends with an error and alerts; it deletes them the next night.
Involved: the business (BASE-F40: measures its usage and serves it)

### HUBS-F23 ERPlora's staff acting on a business from the admin
Status: done
Actor: ERPlora's staff
Screen: admin › Businesses
Steps:
1. The staff enter erplora.com's admin and look for the business by its address or its name; they see its record with its members, its plan, who pays, its usage and what the business still has to receive.
2. They choose the business and an action: "Send the latest state to the Hub", "Retry what the Hub still owes" or, in the record of the session ends, "End the sessions in the Hub now"; the admin says how many are up to date and how many are still owed. A superuser can also "Let its owner buy the internal plans" or "Stop selling it the internal plans" (BILLING-F27).
3. Each action stays in that business's history: who did it, when and which.
In: the staff account with its second factor.
Out: what the action sends to the business and the line of the history.
If it fails: the admin does not create, change or delete businesses, members or paid plans: only their own screens do, so nobody of the staff makes themselves owner of a business or deletes it without its deletion. The mark of the internal plans buys nothing: the owner, if they want, buys it in the Store. Support staff see everything and run no action. For the data inside the business there is the businesses' admin (in the businesses' service).
Involved: the business (receives what is sent again), accounts (the staff account)

### HUBS-F24 Invite a person to a business
Status: done
Actor: owner, administrator, integration
Screen: Members › Invite
Steps:
1. In the business's "Members" tab, the "+" "Invite" opens "Invite to …" with "Email", "Role" (Employee to start with; only the roles below one's own: the owner also hands out Admin; Accountant is for the accountancy firm that keeps the books, which only reads) and "Message (optional)"; below, how many places of the plan are left and, with Accountant picked, "An accountancy firm takes no place on the plan.".
2. They press "Send invitation": "Invitation sent to …" shows and the person appears in the list as a pending invitation, with "Resend" and "Cancel invitation".
3. The person receives an email with who invites them, to which business, with which role, until when it is valid and the link to accept it; if they have no account yet, also how to get in (with Google or by setting their password).
4. "Resend" sends the email again and gives it 7 more days; "Cancel invitation" withdraws it and its link no longer lets anyone in. An integration does the same with the account's session.
In: the email, the role, the message and the business; the session of whoever invites.
Out: the invitation, valid for 7 days, which holds a place of the plan (the accountant's, none); the account of that address if it did not exist, without a password. The business does not receive the person until they accept. Records `hubs.member.invited` (when resent, `hubs.member.invitation_resent`; when cancelled, `hubs.member.invitation_cancelled`).
If it fails: an address that is not valid (too long, for example), the error on the field and "Check the highlighted details." on top until it is corrected; somebody already in the business, "… is already on this business."; with an invitation still valid, "… already has an invitation waiting. Resend it instead." (an expired one is renewed by inviting again). A role equal to or above one's own, "You cannot hand out a role equal to or above yours.". Without places, the dialog says "The plan has no free places left: change the plan or remove someone to invite more people." and sends nothing, save with Accountant picked, which is sent. An address of ERPlora's staff, "This address belongs to ERPlora's staff and cannot join a business.". An account that never proved that address is released before being invited: it loses its password, its second factor, its Google and its sessions, and only whoever opens that mailbox gets in. A manager or an employee invites nobody; a deleted business takes no invitations; a business of another account does not exist for whoever invites. If the email does not leave, the invitation stays.
Involved: accounts (the invited person's account and, if it never proved its address, its release), the business (receives the person when they accept)

### HUBS-F25 Accept or decline an invitation to a business
Status: done
Actor: administrator, manager, employee, accountant
Screen: You have been invited, Businesses
Steps:
1. The invited person enters erplora.com with the invitation's email (or follows its link): "You have been invited" shows one card per business with "… invites you · …"; in **Businesses** and in the Entrance the same invitations show above the list (in the Entrance, several fit in one notice: "You have 2 invitations", with the name of each business and "See the invitations"). To whoever has no business, the Entrance shows them all, to answer them right there.
2. They press the "Accept and enter" icon (✓): they go into the business without typing the password again, with the role the invitation says, and the business is now in their list. If the business opens in a window of its own (installed as a web app), back in the erplora.com tab it says "You are now part of …", with the "Open …" icon to go into it.
3. Or they press the "Decline" icon (✕) and confirm it in "Decline the invitation": "Invitation declined" shows and whoever invited them would have to invite them again.
In: the account's invitations waiting for an answer and still within their 7 days.
Out: on accepting, the person inside the business and the business told, with the list of people up to date; on declining, the invitation deleted. Records `hubs.invitation.accepted` or `hubs.invitation.declined`. The owner and the administrators see the change in "Members" at once.
If it fails: an expired invitation, "This invitation expired. Ask whoever invited you to send it again."; one already answered, withdrawn or someone else's cannot be answered ("This invitation is no longer valid"). Without the email confirmed, "Confirm your email address before accepting the invitation.". An account that joined ERPlora's staff while the invitation waited does not enter: "This address belongs to ERPlora's staff and cannot join a business.". If the plan has no room left, "This business has no seat left on its plan. Ask whoever invited you to free one or to change the plan."; the accountant is not stopped, because it takes no place. Accepting twice gives nothing more, and it never touches the person's other businesses.
Involved: accounts (the session and the jump into the business), the business (receives the person)

### HUBS-F26 Change the role of a person in a business
Status: done
Actor: owner, administrator, integration
Screen: Members › Change role
Steps:
1. In "Members", in the person's row, "Change role" opens "Change the role of …" with the roles that can be given to them.
2. They pick the new one and press "Change role": "… is now …" shows and the row shows the new role.
3. The business receives the list of people with the new role and, if that person has it open, at that moment they see and may do what their new role allows, without their session ending or signing in again.
In: the person and the new role; the session of whoever changes it, who has to rank above the person and above the role given.
Out: the new role and the notice to the business, with that person's session there still open; the role of an unanswered invitation changes without telling the business. Records `hubs.member.role_changed`.
If it fails: one's own role, "You cannot change your own membership."; somebody of an equal or higher rank, "You cannot manage a member whose role is equal to or above yours."; a role equal to or above one's own, "You cannot hand out a role equal to or above yours.". Moving the accountant to another role gives it a place of the plan: with none free, "This plan covers … people and they are all taken." and the role does not change. The ownership is not given from here (HUBS-F28). A manager or an employee changes no roles; a person of a business of another account does not exist for whoever asks.
Involved: the business (BASE-F13: receives the new role and applies it without ending the session)

### HUBS-F27 Remove a person from a business
Status: done
Actor: owner, administrator, integration
Screen: Members › Remove
Steps:
1. In "Members", in the person's row, "Remove" opens "Remove …" ("… loses access to … at once. Their account and their other businesses stay.").
2. They press "Remove from the business": "… was removed from the business" shows and the row goes.
3. The business receives the list of people without them and ends their sessions in that business at that moment, only in that one: if they come back, erplora.com tells them "You don't have access to this hub".
In: the person; the session of whoever removes them, who has to rank above them.
Out: the person out of that business (their account and their other businesses stay), an ownership offer pending to them withdrawn, the notice to the business and the end of their sessions there, retried if the business does not answer. Records `hubs.member.removed`.
If it fails: oneself, "You cannot change your own membership."; somebody of an equal or higher rank (never the owner), "You cannot manage a member whose role is equal to or above yours.". An unanswered invitation is cancelled, not removed: "This person has not answered yet: cancel the invitation.". Whoever still pays for the business (the previous owner after a transfer, while a paid plan or module is charged to them) is not removed: "… still pays for this business. Say who pays from now on first: your billing details are asked when you pay a plan or a module here." or, if the plan is still on their card, "This business's plan is still paid with …'s card: keep it with yours in Billing first.". A business on Free, with nothing paid, is paid by nobody: the previous owner is removed like anybody else.
Involved: the business (BASE-F13: receives the list without them and ends their sessions), billing (who pays for the business)

### HUBS-F28 Transfer the ownership of a business
Status: done
Actor: owner
Screen: Members › Transfer the ownership, Businesses, Billing › Subscriptions
Steps:
1. The owner, in "Members", opens the row menu of a person already in the business and chooses "Transfer ownership".
2. In "Transfer …" they read that the person has 7 days to accept it and that "A paid plan stays until the end of the period already paid; then the new owner pays it with their card, and the current one is not charged again.", type the business's name and press "Offer the ownership": "Offer sent to …: they have 7 days to accept it" shows and, above the list, "Ownership offered to …" with "Withdraw the offer".
3. The person receives an email with the link to **Businesses**, where they see "… offers you …" with the icons "Accept the ownership" (✓) and "Decline" (✕). If they press "Decline", they confirm it in "Decline the ownership": "Offer declined" shows and the owner would have to offer it again.
4. On accepting, "You are now the owner of …" shows: they become the owner and the previous one stays as administrator; the previous one receives an email that tells them their card no longer pays the plan.
5. If the business has a paid plan, the new owner sees it in **Billing › Subscriptions** with "Free from …" and "Paid with another account’s card", and presses "Keep it with my card".
6. In "Keep … with your card" they give their billing details (the previous ones are not theirs), read "For … · nothing is charged today: your card pays it from …" and add their card in the secure payment, in the language of their account: "… keeps …: your card pays it from …" shows.
In: the chosen person, who has to be in the business already; the owner's session and, when answering, that person's; to keep the plan, the new owner's billing details and card.
Out: the offer, valid for 7 days; on accepting, both roles changed at once (always a single owner), the business told and both people's sessions there ended. The paid plan belongs to the business and the card does not: on accepting it stops renewing on the previous payer's card, which is not charged again, and the business keeps it until the end of the period already paid. With "Keep it with my card", the plan and its modules move to the new owner's card from that day, nothing charged today nor twice, and the previous subscription ends without a refund; otherwise, that day the business goes back to Free, as any cancelled plan. If the business comes back to the account whose card pays the plan, it comes back with its payment details, even if the owner in between gave theirs or left the payment half done: their card is still the one that pays it and, for it to renew, they press "Keep the plan" in Billing or in the Store (BILLING-F14). The secure payment the previous owner left open is closed on accepting (it can no longer be paid); if it still completes, it is not applied: it is cancelled, refunded in full (with its corrective invoice) and they get "Your payment for … was refunded" (BILLING-F09). Records `hubs.ownership.requested` and, on the answer, `hubs.ownership.accepted`, `hubs.ownership.declined` or `hubs.ownership.cancelled`; on opening the payment, `billing.checkout.started`; on refunding a payment of somebody who no longer owns it, `billing.checkout.refunded`.
If it fails: to somebody not in the business yet, "Invite this person to the business first: it can only go to somebody already on it."; to oneself, "You already own this business."; with another offer waiting, "There is already a transfer of this business waiting for an answer.". When answering: "This transfer was already answered.", "This transfer expired. Ask the owner to send it again.", "You are no longer on this business." or "This business already changed hands: ask its current owner to transfer it."; if the payment service does not answer when a business with a paid plan is accepted, it does not change hands: "The payment service did not answer. Nothing was charged; try again in a moment.". If it does not answer when closing the payment the previous owner left open, the hand-over is done anyway and the team sees it in the log (`billing.checkout_not_expired`); a payment of that attempt arriving later is refunded. A free business is not accepted if the person already has theirs: "You already have a free business. Change its plan to create another one.". When keeping the plan: without their details, the dialog asks for them first ("Say who pays for this business first: its billing details are another account's."); with an unpaid invoice, "This business has an unpaid invoice: pay it before buying or changing anything."; if it is already paid with their card or on Free, "This business's plan is already paid with your card, or it is on Free: there is nothing to keep.". Only the owner offers, and only the owner keeps the plan with their card; only the chosen person accepts or declines, and only the owner withdraws the offer.
Involved: billing (who pays for the business: the plan stops renewing on the previous card and moves to the new owner's), the business (BASE-F13: receives the new roles and ends both people's sessions)

### HUBS-F29 See the people of a business
Status: done
Actor: owner, administrator, integration
Screen: Members
Steps:
1. On the business's page, the "Members" tab shows the "Team" table: the owner first and each person with their email, their role, their status (inside, pending invitation or expired) and their last access; one's own row carries "You". Tapping a column's header sorts by it, one way and the other.
2. Each row offers only what the person may do with it (HUBS-F24 to HUBS-F28); on a phone it is the same table, with what does not fit under the row opened with its arrow, and, with many people, the next ones arrive on scrolling to the end, instead of pages.
3. Below it says how many places of the plan are used (the accountant takes none) and "What can each one do?", with one line per role, the accountant too; the list changes by itself when somebody accepts, changes role or leaves.
4. "Download" takes the "Team" table in its order, in Excel, PDF or CSV (HUBS-F40).
In: the account's session and the business.
Out: nothing stored.
If it fails: "We could not load the members" with "Retry". A manager, an employee or the accountant sees "You do not have permission to manage this business"; a business of another account does not exist for whoever asks. An unanswered invitation has no joining date.
Involved: accounts (the session), billing (the places of the plan), HUBS-F40 (the download of the list)

### HUBS-F30 Look up the accesses of the people in the admin
Status: done
Actor: ERPlora's staff
Screen: admin › Businesses › Members
Steps:
1. The staff enter erplora.com's admin and open the list of members; they search by the business or by the person's email and filter by role.
2. They see, per access, the business, the person, their role, when they were invited, when they accepted and their last access; each business's record also shows its members.
In: the staff account with its second factor.
Out: nothing stored.
If it fails: the admin invites, changes and removes nobody: only the owner and the administrators do it, in "Members", so nobody of the staff gives themselves access to a business. Support staff look it up too.
Involved: accounts (the staff account)

### HUBS-F31 Send each business its plan, its apps and its people
Status: done
Actor: system, ERPlora's staff
Screen: none; for the staff, admin › Businesses › Plans
Steps:
1. Whenever something the business has to know changes —its plan (when it is paid, changed or ended), a paid app bought or cancelled, a person who joins, changes role or leaves, its billing standing or its VeriFactu authorisation—, erplora.com stores it and, as soon as it is stored, sends the business its whole snapshot: the plan with its caps (people, devices, the limits of its database, the assistant messages a month and the agent replies a month), its paid apps, its people with their role, its status (with a payment pending, also the day and time it is suspended unless it is paid) and its VeriFactu block.
2. The business always keeps the newest snapshot: one that arrives late and is older than the one it has changes nothing. It works with it without asking erplora.com on every sale, so it keeps selling even if erplora.com does not answer.
3. If the staff change in the admin what a plan gives (its caps, its level of apps, its assistant messages or its agent replies a month), on saving they see "… businesses on this plan get the change within 15 minutes." and every business on that plan gets it on the next pass; changing only its texts, its order or its price sends nothing.
4. What a business did not receive is sent to it again every 15 minutes (HUBS-F08) and, every night, every business gets its snapshot again. An update of erplora.com that changes what it keeps (a plan's figure, for instance) also sends it to every business in the next pass, without waiting for the night.
In: the stored change: the payment, the people, the plan's form in the admin or the VeriFactu authorisation.
Out: the business's snapshot, with a version number that only grows. VeriFactu is in every plan, Free too: with the authorisation validated, the business files its records on whatever plan it has. Records `hubs.subscription.changed` when its plan or its apps change.
If it fails: if the business does not answer or refuses the snapshot, it stays owed and is retried (HUBS-F08); the refusal shows on its record in the admin (HUBS-F23). A deleted business gets no snapshot. A change from the admin that does not arrive on the next pass arrives the following night.
Involved: billing (the payment and the plan), fiscal (the VeriFactu authorisation), the business (keeps the snapshot and applies its status, its people, VeriFactu and WhatsApp; the caps and the apps, HUBS-F32 and HUBS-F34)

### HUBS-F32 Apply the plan's caps on people and devices
Status: done
Actor: system, owner, administrator
Screen: Members › Invite
Steps:
1. Each plan says how many people and how many devices at a time it covers in each business: Free, 3 people and 1 device; the paid plans, no cap.
2. On inviting, erplora.com counts the people already in and the invitations still valid, but for the accountant, which only reads and takes no place (as the invited accountant in QuickBooks); without a place, the "Invite to …" dialog says "The plan has no free places left: change the plan or remove someone to invite more people." and sends nothing (HUBS-F24), save to the accountant. Changing the role of someone already in spends no place, save moving the accountant to another role (HUBS-F26).
3. The business gets both caps in its snapshot (HUBS-F31) and applies the devices one: on entering one device more than the plan covers, the session of the one that has gone longest without entering is closed (BASE-F57). People, also those who enter with a PIN, are always the ones in "Members", so erplora.com applies the people cap on inviting; the business shows in its staff how many places are taken, also without the accountant (BASE-F77).
In: the business's plan, its people and its invitations.
Out: the refusal of the invitation or of the role change that does not fit and both caps in the snapshot; nothing else is stored.
If it fails: accepting an invitation when the plan has no room any more is stopped on accepting (HUBS-F25). Moving down a plan removes nobody and closes no session: it stops new invitations until there is room again, and the cap on devices applies on the next sign-in.
Involved: billing (the plan), the business (closes the session of the devices left over and shows the places taken)

### HUBS-F33 Give the business the assistant messages of its plan
Status: done
Actor: system
Screen: none
Steps:
1. Each plan includes a number of assistant messages a month (Free 30, Starter 500, Standard 1,000; from Starter up, each plan doubles the one below; 0 is no assistant); the staff change it in the plan's form (HUBS-F05).
2. erplora.com sends it to the business in its snapshot (HUBS-F31), and again as soon as the plan or the figure changes.
3. Each message counts for the business's month: erplora.com counts it in each turn of the assistant (ASSISTANT-F18) and tells the business how many it has used, out of how many and when they come back, so that it warns at 80 %; at 100 % it lets no more questions be asked until the 1st of the next month (00:00 UTC); to get more, the plan is moved up.
In: the business's plan.
Out: the plan's messages a month, in the business's snapshot, and those spent each month (ASSISTANT-F18).
If it fails: a plan with 0 messages leaves the assistant unused. Loose message packs are not sold.
Involved: assistant (the turn of each message and its count, ASSISTANT-F18), the business (shows what is left and warns at 80 %)

### HUBS-F34 Tell the business which paid apps it may use and why
Status: done
Actor: system, owner
Screen: none; each business's are seen in Store › Modules (BILLING-F31)
Steps:
1. A business has a paid app through its plan (the plan's level includes it) or because it bought it for that business; the free ones need not be on the list: they can always be used.
2. erplora.com sends the business, in its snapshot (HUBS-F31), each paid app it has, where it comes from (the plan or a purchase) and until when, if it was cancelled.
3. The business turns on the ones it has and on its apps page says where each one comes from ("Included in your plan", "Subscribed"); a paid one without the right does not turn on, does nothing it is asked and leads to erplora.com to move up a plan (BASE-F20, BASE-F27).
4. In **Store › Modules**, with the business chosen, the owner sees each app in that business: "Included in your plan" or "You have it" (BILLING-F31).
In: the business's plan and its purchases.
Out: the business's paid apps in its snapshot; nothing is stored.
If it fails: a purchase belongs to a single business: it never gives the app to another, not even to another of the same account. A cancelled one lasts until the end of what was paid. On moving down a plan, at the end of the paid period, the ones only the previous plan gave stop coming in the snapshot and the business blocks them: they are not turned off nor deleted, they keep their data and come back as they were on moving up a plan again; moving up brings the ones of the new level. A paid app the staff put on sale, or move to another level, reaches the businesses whose plan includes it on the next pass (15 minutes at most); the admin says "… businesses whose plan includes it get the change within 15 minutes.".
Involved: billing (the purchases), apps (which app is paid and its level), the business (turns each app on or stops it)

### HUBS-F35 Recognise the businesses' service when it calls erplora.com
Status: done
Actor: system
Screen: none
Steps:
1. When the businesses' service tells or asks erplora.com something (that a business is ready, a person's entry, the VeriFactu authorisation, a filing with the Tax Agency or a WhatsApp), it signs the call with the secret both share and the time.
2. erplora.com checks the signature and the time (at most 5 minutes apart) before reading anything; during a change of secret it also accepts the previous one.
3. The business of the call is the one its address names, never a header nor what the body says; with the right signature, it answers only with that business's data.
In: the signed call.
Out: that door's answer; nothing else.
If it fails: without a signature, with the signature of another secret or with a time more than 5 minutes old, it is refused without doing anything; a person's session, even a staff one, does not open these doors. A notice that names a business other than its address's is refused. These doors are not published to the internet.
Involved: accounts (the signature and each person's entry), fiscal and fiscal_gateway (VeriFactu), whatsapp (the messages), the business (calls)

### HUBS-F36 Keep the sectors and the business types in the admin
Status: done
Actor: ERPlora's staff, system
Screen: admin › Businesses › Sectors and Business types
Steps:
1. On every deploy, erplora.com creates the sectors and business types missing from its starting list (12 sectors and 70 types), without touching what the staff already changed.
2. The staff open "Sectors" or "Business types" in the admin, search by code or name and filter by "Active" (the types, also by "Sector" and by "Vertical"); they change whether it is active from the list itself and, on a sector, also its order.
3. In the form they write the name and the description in English and in Spanish, the icon, the colour and whether it is active; on a sector, also its order; on a business type, its name in a sentence in English and in Spanish (as it reads after "your" and after "tu": "law firm", "despacho de abogados"; the sentences of its sector page name it with it), its sector and its "Vertical", the template a business of that type is born with. A business type has no order: it comes in alphabetical order in each language (HUBS-F37).
4. They save: the business sign-up, the pages of each sector and whoever reads them through the API get them in their language (HUBS-F37).
In: what the staff write.
Out: the sector or the business type, with each text in English and in Spanish.
If it fails: a Spanish name, description or name in a sentence without its accents or copied from the English is not saved and the field says how to fix it; neither are two business types with the same name in one language; a template no app builds is not accepted. An account without the staff mark does not enter the admin.
Involved: public (the pages of each sector), apps (the templates each app builds), accounts (the business sign-up)

### HUBS-F37 Read the sectors and the business types
Status: done
Actor: anyone, integration
Screen: none; Create business and the pages of each sector use them
Steps:
1. Anyone, without signing in, asks for the list of sectors or the list of business types, all of them or a sector's.
2. erplora.com answers with the active ones: the sectors, in the order the staff set; the business types, in alphabetical order of their name in the language of whoever asks, not grouped by sector; each with its code, its name and its description in the language of whoever asks (English when the Spanish is missing), its icon and its colour; each business type, with its sector, its template and its name in a sentence in the language of whoever asks (empty while the staff have not written it).
3. The Create business form fills its "Business type (optional)" with it, and the public website, its sector pages.
In: the language of whoever asks and, if they want, a sector.
Out: both lists; nothing is stored.
If it fails: a sector that does not exist gives an empty list; a deactivated sector or type is not in its list. An API key of the account reads them too.
Involved: public (the pages of each sector), accounts (the business sign-up at the Entrance)

### HUBS-F38 Enter as support the app of a business that allows it
Status: done
Actor: ERPlora's staff
Screen: admin › Businesses (the record of the business), admin › Businesses › Hubs, the business
Steps:
1. A business asks ERPlora's support for help setting it up and, in its app, turns on support access (BASE-F126 of the Hub).
2. The person of support enters erplora.com's admin with their own account and presses "Enter as support" on the record of the business or on its row of "Hubs".
3. The business sends them to erplora.com with the mark of that browser, as in any entry (ACCOUNTS-F28), and erplora.com, which checks that they are ERPlora's staff, sends them back to the business with a single-use pass that says they come in as support, with their name and their email.
4. With the access on, they appear inside the business's app as an administrator, without showing in its team, and the business notes the entry (BASE-F126).
In: the staff account (a superuser or one of the support group) and the business of the record.
Out: a pass that lasts one minute, works only once and only for that business, and a line in erplora.com's log with the account and the business. On erplora.com nobody is added to the business and no seat of its plan is taken.
If it fails: support does not enter ERPlora's own business: neither its record nor its row offers it and it gets no pass (HUBS-F39). With the access off, the business opens no session and shows "This business does not let support in" with "Try again". An account without a platform role (a customer who is no member, staff without a role or a deactivated account) gets no pass: "You don't have access to this hub". Whoever is a member of the business enters with their member's role. With two-step verification turned on in the platform, it first asks for the code of the authenticator app. The support pass does not open the Hub admin, nor the Hub admin's the business's app.
Involved: accounts (the pass of the entry, ACCOUNTS-F28), the business (BASE-F126 of the Hub: the support access and its refusal page), HUBS-F23

### HUBS-F39 Add ERPlora's own business and manage its people
Status: done
Actor: ERPlora's staff, owner, administrator
Screen: none to add it; afterwards, Businesses, Summary and Members
Steps:
1. The business ERPlora invoices with already exists in the businesses' service, at the reserved address `erp`. The staff adds it to erplora.com once, with the identifier it has there and the account that will own it. erplora.com first asks the businesses' service about that identifier and only goes on if it is ERPlora's own business, ready, at its address and not a demo.
2. It is born active, with no plan, no subscription and nobody who pays; its owner is already in it. It shows in **Businesses** as any other, and its page has only "Summary", without plan or usage, and "Members".
3. In "Members", the owner and the administrators invite, change the role, remove and transfer as in any business (HUBS-F24 to HUBS-F29), with no cap of seats; what it explains there says nothing of a plan, of payments or of deleting it.
4. Every change of its accepted people or of its WhatsApp number sends it its snapshot, which here carries only its people, its WhatsApp and a version number that only grows; if it does not receive it, it is retried (HUBS-F08), and every night it receives it again.
5. Each accepted person opens it and enters `erp.erplora.com` with their role (HUBS-F11).
In: the identifier of the business and the email of an active account, with its address confirmed, that is not the staff's.
Out: its row on erplora.com, only one. The businesses' service is sent only its people and its WhatsApp; it is never registered, deleted or recovered there. Records `hubs.business.created`.
If it fails: if the businesses' service does not answer or says something else, nothing is stored; adding it again changes nothing, and with another identifier it is refused. Nobody else can use the address `erp`, and whoever is not an accepted member does not enter, nor does ERPlora's staff as support (HUBS-F38): "You don't have access to this hub". Changing its name, its address, its country, its language or its time zone, connecting a domain to it, saying who pays for it, buying it or changing a plan or a module, deleting it or recovering it is refused with "ERPlora's own business has no plan or payments, and it cannot be changed, deleted or recovered here.", from the panel's assistant too; the admin says the same in its plan and test clock actions. It is not in the Store nor in the filter of Invoices, no check of payments touches it and its usage is not collected (HUBS-F22). It connects its WhatsApp number as any business (WHATSAPP-F11). It has the assistant too: 5,000 messages a month, fixed and with no charge, and with the allowance spent it is not offered a plan up (ASSISTANT-F18). Its fiscal records still go with ERPlora's seal. Its owner cannot delete their account until they transfer it: **Account › Profile** only asks them to transfer it and leads to "Members" (ACCOUNTS-F27).
Involved: accounts (the entry pass and its owner's account), billing (refuses the payments), assistant, whatsapp (its number), fiscal (does not know it), the business (receives its people and its WhatsApp)

### HUBS-F40 Download a list of the panel in Excel, PDF or CSV
Status: done
Actor: any account that can see that list
Screen: the panel's lists, in the toolbar of their table: Businesses, Members, Billing › Invoices and Billing › Subscriptions
Steps:
1. In the list, with the search, the filters and the order they want, they press **Download** (the download icon; on
   the phone, inside the toolbar's "⋮" menu, "List actions").
2. They choose **Excel**, **PDF** or **CSV**. While it is being prepared, the button spins and cannot be pressed again.
3. The whole list comes down as it is searched, filtered and sorted, from all its pages and not only the one on view,
   with the table's columns and their headers in their language; a status, a role, a plan or a module comes out in the
   screen's words ("Active", "Administrator"), never as its code.
4. In the **Excel**, the amounts are figures with the euro's format and the dates and times are dates the sheet shows
   in its language; the first row, with the headers, stays fixed.
5. The **PDF** carries at the top the list's name, when it was downloaded, the filters set and the search; the table's
   header repeats on every page and, with many columns, the page is landscape. The amounts and the dates are written as
   their language writes them.
6. The **CSV** is the same as the Hub's lists: it carries the mark Excel needs to read the accents, the columns
   separated by "," and the amounts with a decimal point in any language, and the dates as `2026-12-08 10:30`. To open
   the list in a spreadsheet there is the Excel. The CSV of Invoices is the accountant's (BILLING-F22).
7. The file is named after the list and the day ("Businesses-2026-12-08.xlsx") and is saved like any download.
In: the list with its search, its filters and its order, and the chosen format.
Out: the downloaded file. Nothing changes. A text a spreadsheet would run as a formula ("=…", "+…") comes out as text.
If it fails: a list of more than 50,000 rows in Excel or CSV does not come down: "This list has more than 50,000 rows,
the most a download takes: filter it more."; in PDF, the cap is 2,000: "This list has more than 2,000 rows, the most a
PDF takes: filter it more or download it in Excel.". It never comes down half way. Without permission to see that list,
it says so as its screen does. If it cannot be prepared for another reason, a notice "The list could not be downloaded."
and the button is ready again. Sessions and API keys, in **Account**, are not downloaded: they are the account's
settings, not lists.
Involved: HUBS-F09, HUBS-F29, billing (BILLING-F22 and BILLING-F23)

### HUBS-F41 Give the business the agent replies of its plan
Status: partial — the quota is on each plan, reaches the business in its snapshot and erplora.com counts and stops it (ASSISTANT-F32); the Hub does not call the agent's door yet
Actor: system
Screen: none
Steps:
1. Each plan includes a number of agent replies a month, apart from the assistant messages: Free, none (it has no agent); Starter and Pro, 1,000; Standard and Enterprise, 2,000; Max, 5,000. A reply is answering a customer's message or a notice of the business. The staff change it in the plan's form (HUBS-F05).
2. If the business buys a capacity level of the agent (BILLING-F46), it has the level's replies instead of its plan's when they are more; they are not added. It counts while the business has it: a cancelled one, until the end of what was paid.
3. erplora.com sends that figure to the business in its snapshot (HUBS-F31), and again as soon as the plan, its figure or the level changes; and stops with the same figure (ASSISTANT-F32).
In: the business's plan and the level it bought.
Out: the business's replies a month (its plan's or its level's), in its snapshot.
If it fails: with no replies in the plan nor a level bought, the business has no agent. Loose replies are not sold: to get more, a level (BILLING-F46) or a bigger plan is bought.
Involved: the business (gets the quota in its snapshot), ASSISTANT-F32, BILLING-F46
