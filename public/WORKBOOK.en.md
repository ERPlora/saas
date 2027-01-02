<!-- generated from WORKBOOK.md sha256:755f4c7c55561f82a1ac0df9e325256b24a268dba8da31399091adc5b6c9f3d8 -->

## What it is for and who it is for

The public web is ERPlora's shop window and the door to signing up. It explains the product with live data (the
plans and their prices come from the same plans that are charged; the apps, from the published catalogue) and leads
to the screen that creates the account.

- Everything it promises the product does today: if something does not exist, the web does not name it.
- The price it shows is the one charged, without VAT, with the tax note next to it.
- It reads in English or in Spanish; the language is chosen by itself (browser) or from the footer of any page.

Who uses it:

- **Any visitor**, without an account: reads, compares, changes the language and starts free.
- **Search engines and assistants**: read the sitemap, the crawling rules, the summary for assistants and the
  structured data of each page.
- **ERPlora's staff** maintain the plans (and with them the web's prices) from the admin.

## Reference adopted

- **Loyverse, Lightspeed, PHP Point of Sale, Shopify and Square**: a hardware page of one's own that names the
  concrete models, tells the printers that work apart from the ones that depend on each case, and makes it clear that
  the drawer goes to the printer's port; Loyverse also warns that the drawer and the printer have to work at the same
  voltage, and Lightspeed pairs the network printer with the tablet (https://help.loyverse.com/help/supported-printers,
  https://help.loyverse.com/help/supported-cash-drawers, https://help.loyverse.com/help/connect-cash-drawer,
  https://help.loyverse.com/help/how-ethernet-printer,
  https://www.lightspeedhq.com/pos/restaurant/hardware/, https://www.lightspeedhq.com/pos/retail/hardware/,
  https://phppointofsale.com/hardware.php, https://www.shopify.com/pos/hardware,
  https://squareup.com/us/en/hardware).
- **Odoo and Microsoft Dynamics 365 Commerce**: they name Epson as the preferred printer brand and say which ones
  work over the network with nothing else and which need another device or a computer
  (https://www.odoo.com/documentation/19.0/applications/sales/point_of_sale/hardware_network/receipt_printers.html,
  https://learn.microsoft.com/en-us/dynamics365/commerce/retail-peripherals-overview).
- **Odoo, Lightspeed and Qamarero**: they tell as an advantage, up front, that the POS opens on any phone, tablet
  or computer from the browser, and the hardware is connected at a single point of the business that the other
  devices share (Odoo's IoT box) (https://www.odoo.com/app/point-of-sale-hardware,
  https://www.odoo.com/documentation/master/applications/sales/point_of_sale/hardware_network.html,
  https://www.lightspeedhq.com/pos/, https://qamarero.com/comandero-digital/).
- **Shopify, Square and Lightspeed**: a home page with a single main call ("Start free") leading to sign-up, plans
  with the monthly price and the annual saving worked out, and the tax note next to the price
  (https://www.shopify.com/pricing, https://squareup.com/us/en/pricing).
- **Stripe, Shopify and Square**: the language switcher in the footer of every page, each language written in its
  own tongue (https://stripe.com, https://www.shopify.com).
- **Odoo and Microsoft Dynamics 365 Business Central**: the list of countries with what the product complies with in
  each, released with the product and not edited by hand
  (https://www.odoo.com/documentation/19.0/applications/finance/fiscal_localizations.html,
  https://learn.microsoft.com/en-us/dynamics365/business-central/dev-itpro/compliance/apptest-countries-and-translations).
- **Lightspeed, Holded, fiskaly and Mollie**: the compliance page names each country's actual fiscal system and what
  is left out (VeriFactu versus TicketBAI in Spain)
  (https://k-series-support.lightspeedhq.com/hc/en-us/articles/53394509875099-Understanding-Spanish-fiscal-compliance,
  https://www.holded.com/es/programa-contabilidad/cumplimiento-fiscal,
  https://www.fiskaly.com/fiscalisation,
  https://help.mollie.com/hc/en-us/articles/26810769614226-How-do-fiscalisation-regulations-work-with-Mollie-Point-of-Sale).
- **llmstxt.org and schema.org**: the summary for assistants and the structured data of organisation, application
  and frequently asked questions (https://llmstxt.org, https://schema.org/SoftwareApplication).

- **AEPD, ICO and CNIL; GitHub**: technical cookies need no consent, so the notice only shows when the web
  measures visits or advertises (https://www.aepd.es/guias/guia-cookies.pdf,
  https://ico.org.uk/for-organisations/direct-marketing-and-privacy-and-electronic-communications/guide-to-pecr/cookies-and-similar-technologies/,
  https://www.cnil.fr/fr/cookies-et-autres-traceurs/regles/cookies-solutions-pour-les-outils-de-mesure-daudience,
  https://github.blog/news-insights/company-news/no-cookie-for-you/).
- **Intercom, HubSpot and Zendesk**: the contact form's message is answered to whoever wrote it, arrives with the
  topic of the page it comes from and what was typed is not lost if something fails
  (https://www.hubspot.com/products/marketing/forms, https://www.zendesk.com/service/messaging/).
- **Shopify POS, Square POS; Safari View Controller and Custom Tabs**: inside an app, a legal text opens in a viewer
  with only the text and a way back, without the rest of the web
  (https://developer.apple.com/documentation/safariservices/sfsafariviewcontroller,
  https://developer.chrome.com/docs/android/custom-tabs).
- **Shopify App Store and Odoo Apps**: the store by sections with search, and each app's page with what it needs
  and its documentation (https://apps.shopify.com, https://apps.odoo.com).
- **Google Play and Shopify App Store**: an app's page starts with its video, which plays when pressed
  (https://support.google.com/googleplay/android-developer/answer/9866151, https://apps.shopify.com).
- **Odoo and Dolibarr**: a real demo, with no account and no card, that opens in the browser, lasts a limited time and
  is deleted with everything inside it; whoever wants to keep their work creates their own account
  (https://demo.odoo.com, https://www.dolibarr.org/onlinedemo).
- **Fresha, SumUp, Clover and Business Central**: neither the home nor the pricing page names other products or gives
  their prices; Square, Toast, Lightspeed, Shopify and Holded do it, at most, on separate comparison pages, dated and
  sourced, which still go out of date (https://www.fresha.com/es/pricing, https://www.sumup.com/es-es/precios/,
  https://www.clover.com/pricing, https://squareup.com/gb/en/compare/square-vs-toast, https://www.shopify.com/compare).

## Before you start

- The web is served from erplora.com; in development, from the SaaS's port 8001.
- The industries come from the taxonomy seeded on every deploy; without it, the list of industries says they are
  still being configured.
- The hub creates the demo: without the hub running, the demo screen says it is not available.

## Screens

### Home
The headline "One ERP. Infinite configurations. Yours." with "Start free", "Try the demo" and "Downloads"; below, the
strip "For businesses of every size", the platform, the apps, the counter app, the ecosystem, the plans, the closing
call, the contact and the guides.

### Plans and prices
"Start free. Scale when you need it." with one card per plan on sale, the sentence that VeriFactu is included in
every plan, the table of what each plan includes and the frequently asked questions.

### Plan detail
The name, the description, the monthly price per hub with the VAT note, "What's included", the button to get started
and "Other plans".

### Industries
"ERPlora for your business." with the business types by sector and, on opening one, its page: the question one would
type into a search engine, the apps made for that business, the frequently asked questions and the links to pricing, apps,
product and compliance.

### Features, Security and Updates
Three product pages: what the platform does, how it protects the data (with "Contact Security Team") and the update
policy (with "Read section 7").

### Compliance
"EU compliance.": three figures, the countries "Ready for real operations." with their fiscal system and the grid
"Other EU countries." with "Not connected yet".

### About us, Collaborate and the "coming soon" pages
ERPlora's mission, the collaborator programme with the free year valued at the price of a year of the plan, and
Blog, Careers and Press, which only announce what is coming.

### Footer
The social icons (Facebook, X, LinkedIn, TikTok and YouTube), each opening its profile in a new tab, the Product,
Company, "Business types" and Support columns, "Made in Madrid." in the copyright line, the legal links and the language switcher
"English · Español".

### Guides
"Guides for choosing your POS and ERP." with a card per guide and its summary; each guide on its own page, with the date
of its last update, its sections in the form of a question, its sources when it cites them, its frequently asked
questions and the closing call to start free.

### Help center and Support
"Help center." with one folded guide per topic and its search; Support, with the three routes to ask for help and
what to tell in the message.

### Contact
"Get in Touch" with the form, "Contact Information" (the support address and the WhatsApp number) and "Response time";
the same form closes the home page.

### Cookie notice and Cookie preferences
The notice, only when the web measures visits, and "Cookie preferences" with one category per block and its switch.

### Legal texts and Responsible declaration
Legal notice, Privacy, Terms and the cookie policy, each on its own page; the responsible declaration in force with
its signed copy and the archive of versions.

### App store and App page
The apps by section with the search and the filters; the app's page with "Overview", its video if it has one,
"Required apps" and, if it has it, "Documentation", with the video of each task that has one under its title.

### Downloads and The ERPlora app
"Two free ways to try ERPlora." with the cloud hub and the counter app per platform, and the installed app's page.

### Demo
"Try ERPlora without signing up." with a card that changes with the moment: what the demo brings and "Try the demo";
the running demo, how long it has left and "Back to my demo"; or why it cannot be had now (switched off, full, too
many from the connection, not available, ended) with what can be done. There is always a way to "Start free".

## States of each screen

| State | What the person sees |
|---|---|
| Loading | The pages arrive whole from the server: no skeleton and no wait. |
| Empty | Without plans on sale, Plans and prices says there are none and paints no tables, and the home leaves out the plans block; without published apps, the home leaves out the grid of apps; without industries, "No business types yet". |
| Error | An address that does not exist shows "Page not found" with the web's menu; a server failure, "Something went wrong on our side", without depending on the database. The demo says on its own screen why it cannot be had now and what to do (PUBLIC-F29 to PUBLIC-F33). |
| No permission | Does not apply: everything is public. The private pages are not in the sitemap and cannot be crawled. |

## Flows

| ID | Flow | Status |
|---|---|---|
| PUBLIC-F01 | See the home page | done |
| PUBLIC-F02 | See the plans and the prices | done |
| PUBLIC-F03 | See the detail of a plan | done |
| PUBLIC-F04 | The price painted is the price charged | done |
| PUBLIC-F05 | See the industries and the page of a business type | done |
| PUBLIC-F06 | Read Features, Security and Updates | done |
| PUBLIC-F07 | Read only what the product does | done |
| PUBLIC-F08 | Read what the web says about security, data and availability | done |
| PUBLIC-F09 | See compliance by country | done |
| PUBLIC-F10 | Get to know the company: About us and Collaborate | done |
| PUBLIC-F11 | Start free from any page | done |
| PUBLIC-F12 | Reach a "coming soon" page or a retired address | done |
| PUBLIC-F13 | Change the language | done |
| PUBLIC-F14 | Search engines and assistants read the web | done |
| PUBLIC-F15 | Read the help and the support page | done |
| PUBLIC-F16 | Write to the team from the contact form | done |
| PUBLIC-F17 | Reach the form from other pages | done |
| PUBLIC-F18 | See the channels and the reply time | done |
| PUBLIC-F19 | Decide about cookies | done |
| PUBLIC-F20 | Read the legal texts | done |
| PUBLIC-F21 | Check the responsible declaration of the invoicing system | done |
| PUBLIC-F22 | Browse the app store | done |
| PUBLIC-F23 | See an app's page | done |
| PUBLIC-F24 | Get the installed app | done |
| PUBLIC-F25 | Know which version of the app is published | done |
| PUBLIC-F26 | Open a public page from the installed app | done |
| PUBLIC-F27 | Reach the demo | done |
| PUBLIC-F28 | Create the demo and go into it | done |
| PUBLIC-F29 | A demo that could not be opened | done |
| PUBLIC-F30 | The demo is switched off | done |
| PUBLIC-F31 | Every demo is taken | done |
| PUBLIC-F32 | Limit of demos per connection | done |
| PUBLIC-F33 | The demo ended | done |
| PUBLIC-F34 | Retire the demos that run out | done |
| PUBLIC-F35 | From the demo to a real account | done |
| PUBLIC-F37 | The demo does not count as a business | done |
| PUBLIC-F38 | Watch an app's video on its page | done |
| PUBLIC-F39 | Know which tablet, phone or computer, printer and cash drawer to buy | done |
| PUBLIC-F40 | Read the guides for choosing a POS or an ERP | done |

### PUBLIC-F01 See the home page
Status: done
Actor: visitor
Screen: Home
Steps:
1. The person opens erplora.com and sees "One ERP. Infinite configurations. Yours." with three buttons: "Start free", "Try the demo" and "Downloads"; under them, the strip "For businesses of every size" leads to "POS for bars", "POS for restaurants", "Hair salon software" and "All industries" (PUBLIC-F05). In Spanish, the page title, its search description, the headline and the paragraph above use the words a business in Spain searches with (TPV, VeriFactu invoicing, ERP for small businesses and the self-employed, and bars, restaurants and hair salons in Madrid and the rest of Spain); they are not a literal translation of the English.
2. Scrolling down they find the platform, the apps, the counter app, the ecosystem (every app on every plan and, in a sentence of its own, the same one as on Pricing: "VeriFactu included in every plan, Free too, at no extra cost." with "Read our responsible declaration"), the plans (every one includes all the apps and each card gives its price per hub), the closing call and the contact form, beside "ERPlora is a company from Madrid that sells across Spain."; the guides close the page, one card per guide with its question, except the guides of alternatives, which name other products, and "All guides", which leads to all of them (PUBLIC-F40). Each section starts with its label, its title and its intro, centred.
3. The apps are a single grid of twelve, the first of the published catalogue by section and name, each one once; the plan cards are the plans on sale, the free one first, all the same height and with the button at the bottom.
In: the published app catalogue and the plans on sale.
Out: nothing saved; the structured data of the organisation and of the application (PUBLIC-F14).
If it fails: without published apps the grid of apps is left out; without plans on sale, the plans block. The cards state the price without VAT with its note, never a total with VAT. The home's figures are not typed by hand: the number of apps and the prices come from the data. The home speaks only of ERPlora: it names no other product and gives no other product's price.
Involved: hubs (the plans), apps (the catalogue), accounts (the entrance)

### PUBLIC-F02 See the plans and the prices
Status: done
Actor: visitor
Screen: Plans and prices
Steps:
1. The person opens "Pricing" and sees "Start free. Scale when you need it.", that every plan includes all the apps, and one card per plan one can start with (Free, Starter and Standard), with the monthly price per hub, its features, how many apps can be turned on at once ("Up to 20 apps turned on at once"; with no cap, or a cap the catalogue does not reach, "All the apps turned on at once", and in the table, "Unlimited"), the assistant messages a month, the agent's replies a month on the paid plans ("AI agent: 1,000 replies a month") and, on the plans that include it, "Your own domain for your website (www.yourbusiness.com)". Under the cards, once on the page and not on every card, "VeriFactu included in every plan, Free too, at no extra cost." with "Read our responsible declaration", which opens the responsible declaration; then the VAT note.
2. If the plan has an annual price, the card states the year's price and the months it saves ("≈ €299.90/year · 2 months free"), worked out from the two prices; if every paid plan saves the same, the header says it once ("Pay for the year and get 2 months free.").
3. Further down, "More capacity": the upgrade plans (today Pro, Enterprise and Max), each with its monthly and annual price, its description and its features, and "Available once you are on Starter" instead of the sign-up button; one button, "Start free and upgrade whenever you want", leads to the sign-up (PUBLIC-F11).
4. Then the table of what each plan includes (the upgrade plans too), with the apps each one can have turned on at once, the same cap the Hub applies ("Unlimited" with no cap), the messages of the "AI assistant" and the replies of the "AI agent" ("Not included" on Free), and its "Own domain" ("For your website" or "Not included"), with the sentence that every plan is priced per hub and one hub covers all the devices and users (on a phone, each plan is a card and the name of each row reads whole, on two lines when it does not fit on one); and the frequently asked questions, where the one on switching plans explains that moving down turns no app off: with more apps turned on than the new cap, they stay on and no more can be turned on until under it, and the one on VAT ("Is VAT included in these prices?") says that prices exclude VAT and that, for now, ERPlora only sells to payers billed in Spain: the VAT comes from the billing address; the mainland and the Balearic Islands add 21%; the Canary Islands, Ceuta and Melilla go without VAT and only to businesses and professionals, who give their tax ID and account for the IGIC or the IPSI themselves; and the one on VeriFactu ("Is VeriFactu charged separately?") answers no: it comes with every plan, Free included, and once set up every invoice and receipt is recorded, carries its QR code and is sent to the AEAT, except in the Basque Country and Navarre, which have their own systems. Nothing is offered by contact.
5. Under the table, "The assistant helps you work. The agent works for you when nobody is there.", with "What each one does", which leads to that part of "Features" (PUBLIC-F06). Four of the frequently asked questions are about the two: "What is the difference between the assistant and the agent?", "What does the agent never do on its own?", "What happens if the agent runs out of replies?" (nothing extra is charged: the customer gets a short apology and the conversation is flagged for the team) and "How do I get more replies from the agent?" (with a bigger plan and, while there are capacity levels on sale, with one of them, each with its replies and its price).
In: the plans on sale, the upgrade plans too (active and not internal), in the order staff give them.
Out: nothing saved; the structured data of the frequently asked questions, taken from the same list as the accordion.
If it fails: without plans on sale, the page says so, offers "Contact us" and paints neither tables nor "More capacity"; without upgrade plans, there is no "More capacity". If the annual price saves no whole month, the card states only the year's price, without "months free". A plan without assistant messages does not name them; one without agent replies does not name the agent on its card either, and without capacity levels on sale the answer only speaks of moving up a plan; one without an own domain does not name it either, and if no plan on sale includes one, the table has no such column. Neither the VAT question nor the note under the prices says that ERPlora sells to a country the payment does not sell to (VIES, the reverse charge, the United Kingdom). Neither the VeriFactu sentence nor its question says that the software is approved, certified or endorsed by the AEAT: the Tax Agency does not approve software, and what exists is the maker's responsible declaration. The page does not compare itself with other products: it names none and gives none of their prices.
Involved: hubs (the plans), billing (the charge, PUBLIC-F04; who is sold to, BILLING-F02)

### PUBLIC-F03 See the detail of a plan
Status: done
Actor: visitor
Screen: Plan detail
Steps:
1. The person reaches the page of a plan (by its address or from "Other plans" of another plan).
2. They see the name, the description, the monthly price per hub with the VAT note and "What's included", with the apps that can be turned on at once and, if the plan includes it, the own domain for its website.
3. They press "Get Started" and reach the sign-up (PUBLIC-F11); "Other plans" leads to the other plans on sale.
In: the plan by its identifier.
Out: nothing saved.
If it fails: an internal, retired, upgrade or non-existent plan gives "Page not found". "What's included" is the plan's list without the rows that are only a separator line.
Involved: hubs (the plans), accounts (the entrance)

### PUBLIC-F04 The price painted is the price charged
Status: done
Actor: system
Screen: none
Steps:
1. A plan's price (monthly and annual) lives in a single place, without VAT; the home, Plans and prices, the plan detail and Collaborate read it from there.
2. Charging a plan uses that same amount and the Stripe price pasted on the plan; staff cannot save a Stripe price that charges another amount, in another currency or with VAT included.
3. VAT is worked out at checkout, from the buyer's billing address, and the web says so next to every price.
In: each plan's monthly and annual price and its Stripe prices.
Out: nothing saved.
If it fails: a Stripe price that does not match the plan's is refused when saving it in the admin, with the reason; if Stripe does not answer, it is not taken as valid. So the web cannot show one price and the payment charge another.
Involved: hubs (the plans), billing (the charge and the price check)

### PUBLIC-F05 See the industries and the page of a business type
Status: done
Actor: visitor
Screen: Industries
Steps:
1. From the home's strip or the footer's "Business types" column, the person opens "POS for bars", "POS for restaurants" or "Hair salon software", or "All industries", where they see "ERPlora for your business." with the business types, which they can filter by sector.
2. They open one and see the headline with the question they would type into a search engine ("Appointment and POS software for your hair salon" for a type whose template brings the appointment book; "POS and ERP software for your restaurant" for one with a point of sale; for a type whose template brings no point of sale, such as an accountancy, "ERP software for your accounting firm"), an opening whose first sentence says what ERPlora is for that business (the appointment book with online booking, checkout and invoicing; the point of sale with tables, orders sent to the kitchen and reservations; or the point of sale with the catalogue, customers and invoicing) and is the description a search engine shows, followed by the entry price and how many apps there are; under it, in small print, the business type's own description, when it has one (the bar's speaks of drinks, tapas, cocktails and table management) and written in whole phrases, which is what sets the page of a bar apart from that of a pub or a pizzeria; the apps made for that business type, with how they are turned on (the template the business's Home suggests, or one at a time), and its frequently asked questions, among them the same one as Pricing, "Is VeriFactu charged separately?", with the same answer. Its sentences name the business type as it reads after "your" ("Apps made for your law firm", "Start your IT services company with ERPlora"), never by its name in the list. It never says the business comes with them out of the box: every business is born with every app off.
3. At the bottom they have, in hospitality, the guides to choosing a POS and to a free POS for a bar, and in hair and beauty, the one to choosing software for a hair salon (PUBLIC-F40); a fast food place has its own before them, the one on the software a fast food place needs, and a barbershop the one on online booking in a barbershop. Then the links to pricing, the app store, the product and compliance, with the same sentence as Pricing under them, "VeriFactu included in every plan, Free too, at no extra cost." with "Read our responsible declaration", and "Get started free" and "Browse apps".
In: the active sectors and business types, with their description, and the published apps of their sector.
Out: nothing saved; the structured data of the application and of the frequently asked questions, with the VeriFactu one.
If it fails: a business type that does not exist or is inactive gives "Page not found"; a retired code leads for good to the current one. Without apps for that business type the apps block is not painted. A business type without its name for a sentence is called "your business", and one without a description paints no small print: a type no app does anything of its own for (a vacation rental, a warehouse) has none, because the description names only what the apps do (PUBLIC-F07). The page names no law other than VeriFactu, and does so with the sentence and the question of Pricing, not with copy of its own: compliance has its own page (PUBLIC-F09).
Involved: hubs (the taxonomy and the plans), apps (the catalogue)

### PUBLIC-F06 Read Features, Security and Updates
Status: done
Actor: visitor
Screen: Features, Security and Updates
Steps:
1. In "Features" they read what the platform does: the point of sale, the catalogue, the assistant and the counter app. Below, "One helps you work. The other works for you." explains with examples the difference between "The assistant" (the person opens it, it does only what they can do and asks to confirm; on every plan) and "The agent" (it works when nobody is there: it answers on WhatsApp and does the "Ask the agent" step of the automations; only on the paid plans, with "Replies of each plan", which leads to the table of PUBLIC-F02), and "What the agent never does on its own".
2. In "Security" they read four blocks (access, data, infrastructure and compliance) and "Contact Security Team" takes them to the contact form.
3. In "Updates" they read why ERPlora updates without asking, what it commits to in return, when it warns and how to leave; "Read section 7" opens the terms.
In: nothing; the pages' text.
Out: nothing saved.
If it fails: the three pages say what the platform gives, never what technology it is built with. What they promise about security is guarded by PUBLIC-F08. The agent answers on WhatsApp: no page says that it answers the chat of a website nor email.
Involved: none

### PUBLIC-F07 Read only what the product does
Status: done
Actor: visitor
Screen: Home, Plans and prices, Features, Collaborate, the page of a business type
Steps:
1. The person reads the home, Plans and prices, the product pages, the one of their business type and Collaborate to get an idea of what ERPlora does.
2. Everything named exists today in the apps: point of sale, invoicing with VeriFactu, inventory, customers, appointments and bookings, staff and time tracking, kitchen and tables. The same goes for the description of each business type (PUBLIC-F05): it promises no dental chart, consent forms, room management, bills of materials or anything else no app does.
3. No page names a product of the competition or gives its price: the web speaks only of ERPlora. The only exception is the guides of alternatives (PUBLIC-F40), which name it without giving its price.
4. The number of apps is the same on every page, in `llms.txt` and in the structured data: that of the apps the catalogue lists, read from it and never typed into a text; no page says more apps than it lists.
In: nothing; the pages' text, checked against the product's apps.
Out: nothing saved.
If it fails: an online shop, accounting, payroll, support tickets, TicketBAI, the 303, 390 and 347 tax returns, warehouses with lots and expiry dates and bank reconciliation are not advertised, because no app does them; an own domain is advertised only on the plans that include it and only for the business's public website, never for the app, which stays at its erplora.com address (HUBS-F17): the card of each of those plans, its column in the Plans and prices table and the terms of use, which name those plans, say so; with no plan on sale that includes one, none of those pages names it; the home's strip links businesses served today (bars, restaurants and hair salons) and the rest of the industries.
Involved: hubs (the copy of each plan and whether it includes an own domain; HUBS-F17)

### PUBLIC-F08 Read what the web says about security, data and availability
Status: done
Actor: visitor
Screen: Security, Plans and prices, Home, About us
Steps:
1. The person reads what Security, the pricing FAQ, the home and About us say about access, data and availability.
2. They read what works today: server sessions in secure cookies, a one-time code to enter the business, sign-in with Google, salted password hashing, encryption in transit and at rest, HTTPS only with TLS 1.2 or 1.3, post-quantum encryption on the connection with the browsers that support it, AWS in Ireland with its web firewall, continuous backups from which the data of any moment of the last 14 days is recovered, keeping what was already sent to the tax agency, and high availability.
3. To "Where is my data stored?" the answer is the European Union, on Amazon Web Services, in its Ireland region; of the AI it says only "The AI has no direct access to the database.", without naming which AI it is, who serves it or where; what it receives is said by the privacy policy; and the link "Read the privacy policy". The home says the same of the AI, in its "AI assistant" cell, and nothing else.
In: nothing; the pages' text, checked against the infrastructure and the privacy policy.
Out: nothing saved.
If it fails: no availability agreement with a percentage, 24/7 support, regular audits, penetration test reports, end-to-end encryption or sign-in with GitHub is promised, and never "your data never leaves the EU" or "EU-only data", which would contradict the privacy policy. No marketing page names the AI model, its provider or where it is served. No page or plan promises going back to a moment of the last 14 days without saying that what was already sent to the tax agency is kept: a business that invoices with VeriFactu is not given back whole, it gets back what it lost from a copy of that moment.
Involved: hubs (the database line of the plans' cards, with the same promise)

### PUBLIC-F09 See compliance by country
Status: done
Actor: visitor
Screen: Compliance
Steps:
1. The person opens "Compliance" from the footer of any page (or from the page of a business type) and sees "EU compliance." with three figures: the EU countries where they can sell, those connected to their fiscal system and those not yet.
2. Under "Ready for real operations." they see Spain, "Connected", with VeriFactu: every invoice and receipt is recorded in an unalterable chain, carries its QR code and is sent to the AEAT; "VeriFactu included in every plan, Free too, at no extra cost."; and what is left out: the Basque Country (TicketBAI) and Navarre have their own systems, which ERPlora does not connect to yet. "Read our responsible declaration" opens the declaration.
3. Under "Other EU countries." they see the rest, each with "Not connected yet": they can create their business and sell, and should check with their adviser what their country requires before using the point of sale there.
In: the countries where a business can be created and the fiscal systems the apps connect to.
Out: nothing saved.
If it fails: a country only shows as connected when an app really connects to its system; no regulations of other countries that nobody has checked are named. Spain comes first and the rest in alphabetical order in the reading language.
Involved: hubs (the sign-up countries), the business's verifactu (the connection to the AEAT)

### PUBLIC-F10 Get to know the company: About us and Collaborate
Status: done
Actor: visitor
Screen: About us, Collaborate
Steps:
1. "About Us" says that ERPlora is a company from Madrid and tells the mission, how each business's data is kept and that every app is ERPlora's. Outside the legal texts, the web says where the company is from in one word, Madrid: on "About Us", in the home's contact block, in the footer of every page ("Made in Madrid"), in the summary for assistants and in the organization's structured data (the Community of Madrid and Spain, with no town nor street); the registered address appears only in the legal notice, the responsible declaration and the billing details (PUBLIC-F20).
2. "Collaborate" explains the programme in three steps and offers a full business free for a year, valued at what a year of the cheapest paid plan costs (its annual price), with the sectors and business types there are today; "Apply Now" leads to the contact with the programme's subject.
3. The company's old address leads for good to "About Us"; Blog, Careers and Press are "coming soon" pages (PUBLIC-F12).
In: the plans on sale and the taxonomy (active sectors and business types).
Out: nothing saved; the application arrives as a message of the contact form.
If it fails: without a paid plan on sale, Collaborate does not invent a value; without a taxonomy, it states no figures. There is no developers page: there are no third-party apps.
Involved: hubs (the plans and the taxonomy)

### PUBLIC-F11 Start free from any page
Status: done
Actor: visitor
Screen: Home, Plans and prices, Plan detail, Industries, Features, Compliance
Steps:
1. The person presses "Start free" (header, home, industries, features), "Get started" (paid plan cards) or "Get Started" (plan detail) on any page. The button responds from the first moment, even if the page has not finished loading, and can be opened in another tab: it is a link, like every button of the public web that leads to another page.
2. They reach erplora.com's entrance, already open on the tab that creates the account (ACCOUNTS-F01).
3. They create the account and their business, which is born on the Free plan; the paid plan is chosen afterwards, from the panel.
In: nothing: the button only says to open the tab that creates the account.
Out: nothing on the web; the account and the business are created by the sign-up.
If it fails: the free plan's card and its row in the plans table say "Start free" and a paid plan's "Get started", because every business starts on Free. Choosing a plan or an industry on the web does not preselect it at sign-up. On a phone, the header's links are in the three-bar menu, which opens from the first moment, even if the page has not finished loading or its script never arrives. With the menu open, the Tab key goes round inside it and the page behind cannot be reached until it closes, with the cross, the backdrop or Esc.
Involved: accounts (the entrance and the sign-up), hubs (the business on Free)

### PUBLIC-F12 Reach a "coming soon" page or a retired address
Status: done
Actor: visitor
Screen: Coming soon
Steps:
1. Blog, Careers and Press show their headline and what will come; they are not indexed and no menu links them.
2. An old address of the store (the marketplace, the solutions or the modules) leads for good to the app store; the company's, to "About Us".
3. The developers page and the local bridge page no longer exist: they give "Page not found".
In: nothing.
Out: nothing saved.
If it fails: a retired address never shows the panel's application in its place: it either leads to its successor or gives "Page not found".
Involved: apps (the store)

### PUBLIC-F13 Change the language
Status: done
Actor: visitor
Screen: Footer
Steps:
1. Each page has an address per language, with the language in front: the Spanish one, with its words in Spanish and without accents (`/es/precios/`, `/es/caracteristicas/`, `/es/sectores/`, `/es/legal/privacidad/`), and the English one (`/en/pricing/`); identifiers are not translated (`/es/apps/sale/`, `/es/sectores/hair_salon/`) and the declaración responsable has the same name in both languages. Each address always reads in its language, whatever the browser or the saved choice say, and never leads to another.
2. Whoever enters an address with no language in front (`/`, `/pricing/`, an old link or a search engine's) goes to the same page in their language, with whatever the address carried after the `?`: the one they chose before; if they never chose, the first of their browser's that the web speaks; and if they ask for none, as a search engine, Spanish.
3. In the footer of any page they press "Español" (or "English"); the same page comes back at the address of that language, with the active language marked, and the page's links lead to pages in that language.
4. The choice lasts a year: whoever chose English goes to the English address from an address with no language even with a browser in Spanish.
In: the chosen language and the page to go back to.
Out: the language choice in the browser; an account's preference is not touched (it belongs to the panel). The panel, the sign-up, the sign-in and the API keep their addresses and still speak the chosen language or, without a choice, the browser's, and the API with no language answers in English.
If it fails: a language not on the list changes nothing; a page to go back to that is not erplora.com's is ignored and the person goes back to the page they came from; if that is not known either, to the home. An address of one language with the other's words (`/es/pricing/`, `/en/precios/`), one that does not exist or one with no language in front that is no page of the web gives the web's "Page not found", never the panel's application. The old addresses that only lead to another page now (`/company/`, `/marketplace/`, `/documentation/`…) have one address, with no language in front, and lead to the page in the visitor's language. A form sent to an address with no language in front gives "Page not found": it is never redirected, because it would lose what was sent.
Involved: none

### PUBLIC-F14 Search engines and assistants read the web
Status: done
Actor: system
Screen: none
Steps:
1. The crawling rules give each known search engine and assistant its own group, which keeps the private parts out and lets them into the public web; outside production, nothing may be crawled. No private part lives under `/es/` or `/en/`.
2. Each page states its own address (canonical) and its pair in the other language: `hreflang` `en` and `es`, and `x-default`, the address with no language in front, which takes each visitor to their language; all three in both versions. Each page of the sitemap carries a title and a description of its own, which no other repeats, and the same or others of its own when its link is shared, with the page's language; the title of the home, pricing, features, security, updates, "About Us" and the app store says it is a POS and ERP.
3. The sitemap lists the public pages (Compliance, Collaborate and the guides included, each guide with the day of its last update), each active business type and the page of each published app, each at its two addresses with the language in front (none without it) and with its pairs; the summary for assistants tells what ERPlora is (a company from Madrid that sells across Spain; also that VeriFactu is included in every plan, Free too, at no extra cost), says how the assistant and the agent differ, links the pages that answer what a buyer asks, lists the apps of the live catalogue, the active business types and the guides, and also links the Spanish address of the pages to start with, of each guide and of each business type; every link carries the language in front, English in the English part and Spanish in the Spanish one.
4. The home, pricing, the industries, each app and each guide carry their structured data, in the page's language and with its addresses, with the entry plan's price and the systems it runs on: web, Windows, Linux and Android; the home's description of ERPlora says that VeriFactu is included in every plan, Free too, and the organisation gives as its address only the Community of Madrid and Spain, with no street and no town, and Spain as the area it serves, with the company name and the tax ID of the legal notice and the official profiles the footer links (Facebook, X, LinkedIn, TikTok and YouTube), with no founding date. Each guide carries its article, with its dates, and its frequently asked questions, the same ones read on the page.
5. Every day, in production, the search engines that take notices (Bing, which ChatGPT search leans on) are told about the sitemap's pages, at both their addresses, so they read them that same day; outside production, none is told.
6. The daily notice holds only what changed since the last notice the search engine accepted: the new pages, the ones that say something different and the ones gone from the sitemap. What a page says is what a search engine reads of it: the title, the description, whether it may be indexed, its addresses (its own and the one in the other language), its structured data, the text, where its links lead and what its images show. A change of design or of the build (colours, styles, stylesheets and scripts) does not count, nor does what changes on every visit while the page says nothing new, such as the security codes. A day with no change tells nobody. The first time, or if what is remembered of each page is lost, all of them are notified once; if the way the pages are read changes, what is remembered of each one is brought up to date that day without notifying any.
In: the published catalogue, the plans on sale, the taxonomy and the request's address; for the daily notice, the web's public address.
Out: for each page notified, what it said when the search engine accepted the notice; the daily notice to the search engines.
If it fails: the private pages never appear in the sitemap, the summary or the notice, and carry the no-index mark; the "coming soon" pages, the help and the support page are not indexed either. No page and no file for machines names the registered office, except the legal notice and the responsible declaration (PUBLIC-F20). If the search engine rejects the day's notice or does not answer, the submission ends in an error and the ERPlora team's alarm goes off, and nothing is taken as notified: the next day the same is notified again. A page that cannot be read is neither notified nor taken as gone: it stays in the log with its error and is read again the next day. With no notice key configured (the normal case in development) nobody is told and it is not an error. The web's texts are translated with the language catalogues (English as the source and its Spanish).
Involved: apps (the catalogue), hubs (the plans and the taxonomy)

### PUBLIC-F15 Read the help and the support page
Status: done
Actor: visitor
Screen: Help center and Support
Steps:
1. From the footer, "Help Center" opens "Help center." with one guide per topic (getting started, installation, users and roles, settings and frequent questions), each folded; opening one shows it whole.
2. The page's search keeps only the guides that contain what was typed; if none does, it says "No guides found".
3. "Support" offers three routes: "Search the Help Center", "Contact support" (the form) and "Email the team" (the support address), and explains what to tell so the team can reproduce the problem and what never to send (passwords, PINs, recovery codes).
4. The old documentation page leads to the help center for good; each app's documentation is on its page in the store.
In: the guides published with the web, in English and in Spanish.
Out: nothing saved.
If it fails: a guide not yet translated is read in English, and so is a language without guides; nothing that is not a guide is ever shown. The help and the support page are not indexed.
Involved: ASSISTANT-F27

### PUBLIC-F16 Write to the team from the contact form
Status: done
Actor: visitor
Screen: Contact
Steps:
1. On "Get in Touch" (or at the end of the home page) the person writes first name, last name, email, the phone if they want and what they need, and presses "Get in touch".
2. Before sending, the page marks the empty required fields and a mistyped email, and moves to the first one.
3. Once sent, the same page comes back with "Thanks! We received your message and will reply within 4 business hours."; the team gets it in the support mailbox and, when answering it, the answer goes to the person.
In: what was written in the form.
Out: an email to the support mailbox that is answered to the person; the web does not keep the message.
If it fails: an empty required field, an invalid email, too many messages in a row from the same network or a failure sending the email come back to the form with their reason ("Enter a valid email address.", "Too many messages from your network. Please try again in a little while.", "Sorry, something went wrong sending your message. Please try again.") and with what was typed in place, once; nothing is sent.
Involved: none

### PUBLIC-F17 Reach the form from other pages
Status: done
Actor: visitor
Screen: Contact
Steps:
1. "Contact" in the menu and the footer, "Contact support" on Support and "Contact us" on Industries open the form; Plans and prices only offers it when no plan is on sale (PUBLIC-F02).
2. From Collaborate, "Join the Program" and "Apply Now" open it on the collaborator programme's topic; from Security, "Contact Security Team" opens it on the security topic.
3. The topic travels with the message: the team reads it in the email's subject.
In: the page the person comes from.
Out: the topic in the subject of the email to the team.
If it fails: a topic the web does not know is ignored and the message goes without a topic.
Involved: none

### PUBLIC-F18 See the channels and the reply time
Status: done
Actor: visitor
Screen: Contact
Steps:
1. On "Get in Touch", "Contact Information" shows the support address and the company's WhatsApp number, written to be read (+34 643 75 90 40) with the WhatsApp icon; the number opens the chat in WhatsApp. It is presented as a WhatsApp number, never as a phone number nor as a link to call. "Response time" says "Within 4 business hours".
2. The footer, Support, the home page's contact block, the terms of use, the error pages and the sign-in's error screen give the same support address; the Support column of the footer and the home page's contact block also give the same WhatsApp number, with its icon, which opens the chat, and the form, the sent notice and the home page ("4 h") give the same reply time.
In: nothing.
Out: nothing saved.
If it fails: no page promises round-the-clock attention or another reply time; the support address, the WhatsApp number (from which the link to the chat comes) and the reply time are written in one place, so they cannot contradict each other.
Involved: PUBLIC-F39 (the devices page links to the support WhatsApp)

### PUBLIC-F19 Decide about cookies
Status: done
Actor: visitor
Screen: Cookie notice and Cookie preferences
Steps:
1. While the web does not measure visits, it only sets the technical cookies (the session, the forms' protection, the language, the theme and the cookie choice) and shows no notice: there is nothing to consent to. The cookie policy says so: no analytical cookies and no notice. An app's video does not ask for it either: it loads nothing from YouTube until someone plays it (PUBLIC-F38), and the policy says what its player keeps then.
2. If measuring visits is turned on, every page shows the notice until the person chooses "Accept All", "Decline" or "Customize", and the cookie policy says the notice shows until a choice and names the cookies of that measuring. The phone menu, when opened, lies over the notice, so its buttons show and can be pressed; when it closes, the notice is still there.
3. "Cookies" in the footer opens "Cookie preferences": the "Essential cookies", "Always active", and each optional category ("Analytical cookies", "Marketing cookies") with its cookies and its switch; the choice lasts a year.
4. Without accepting the analytical ones no measurement loads, and on the password and code screens it never does.
5. Accepting them also lets erplora.com keep in the cookie `signup_origin`, for 30 days, where the person first came from, to save it with their account if they create one (ACCOUNTS-F52); the cookie policy names it among the analytical ones.
In: the person's choice.
Out: the choice, kept in the browser; the cookies of a declined category are deleted.
If it fails: the essential cookies are never deleted (they would sign the person out); if the server's fast memory does not answer, the page goes out anyway and the cleaning happens on the next one; the cookie policy never promises a notice the web does not show.
Involved: accounts (the sign-in screens, ACCOUNTS-F52)

### PUBLIC-F20 Read the legal texts
Status: done
Actor: visitor
Screen: Legal texts
Steps:
1. In the footer, "Legal Notice", "Privacy" and "Terms" open each text on its own page; the cookie policy opens from the privacy policy. The legal notice gives the company name, the tax ID, the full registered office and the entry in the Commercial Registry of Madrid (sheet, entry and EUID); the full office is also in the responsible declaration, written the same way; the privacy policy and the terms name ERPLORA CLOUD S.L. with its tax ID and send to the legal notice with "Its registered office is stated in the", and the privacy policy places the controller in "Madrid, Spain.".
2. The privacy policy names who the data is entrusted to: Amazon Web Services in the Ireland region for hosting, OVH for email (sending the service's email and the erplora.com mailboxes), and, as an open list, because they are chosen and changed after tests, the providers of the language models of the assistant and of the agent, Alibaba among them, from its servers in Frankfurt, when models such as Qwen, DeepSeek or GLM are used; the others may process the data outside the European Economic Area under the standard contractual clauses of their data processing agreements and do not train on them; the current list is asked for at the privacy mailbox. It also says what the models receive (what is part of each conversation, through a gateway of our own, with no access to the database) and that the agent sends the messages customers write on WhatsApp, and the data to answer them, on behalf of the business, which can switch it off whenever it wants. Apart from those processors, it names Brave Search, in the United States, which receives the queries of the assistant's web search and keeps them for up to 90 days: its data processing addendum leaves them out and the Standard Contractual Clauses do not cover them. It also names Google, which serves from YouTube the videos that explain the apps, on their page and in the hub's help, and receives the IP address and the browser data of whoever plays one, never before. It also says what is kept of a conversation with support and until when: the messages, the files and where it was written from, until the account is deleted (SUPPORT-F05).
3. The terms give the numbers the product keeps: the days of the exit package, the days a suspended business waits before it is deleted, the days after which a deleted business's database and files are erased, except its sales, invoices and other fiscal documents, which are kept for the 6 years the law requires in an archive nobody can change or delete (the Hub's BASE-F109), and the trial of the plans on sale (none if none has one); and they name the plans on sale that include an own domain for the business's public website (none if none includes one), with the app and the way into the business on erplora.com. Their section 3.1 says where ERPlora sells its paid plans, the same as the payment does: for now, only to customers whose billing address is in Spain; on the mainland and in the Balearic Islands, with Spanish VAT; in the Canary Islands, Ceuta and Melilla, only to businesses and professionals, with their tax ID and without Spanish VAT (the customer accounts for the IGIC or the IPSI); the free plan is not affected. Their acceptable use forbids keeping, redistributing or training on the web results the assistant brings, as its provider's terms ask.
In: the plans on sale (the terms).
Out: nothing saved.
If it fails: no text names a provider no longer used or another hosting, nor promises that a web query never carries personal data (that is a rule given to the model, not a guarantee), nor a consent or a switch for the assistant that the hub does not have (the assistant is used when someone writes to it: in the hub, with the messages the plan gives; in erplora.com's panel, with the account's), and no link between texts leads to a page that does not exist. The terms neither sell to a country the payment does not sell to nor leave out one it sells to: selling outside Spain again changes section 3.1 and the version of the terms.
Involved: hubs (the plans), billing (who is sold to, BILLING-F02), ASSISTANT-F14, SUPPORT-F05

### PUBLIC-F21 Check the responsible declaration of the invoicing system
Status: done
Actor: visitor
Screen: Responsible declaration
Steps:
1. "Responsible declaration" in the footer (and the updates clause of the terms) opens the version in force, with its version, its mode and whether it is signed.
2. If it is signed, it offers to open the signed copy and to download it, and explains that the signature is only checked by downloading it and opening it with a validator.
3. Below, the archive of every version: the current one marked in force and the earlier ones superseded; each opens at its own address.
In: the versions of the declaration published with the web.
Out: nothing saved.
If it fails: a version that does not exist, or the copy of a version not signed yet, gives "Page not found": never a broken file.
Involved: PUBLIC-F40 (the VeriFactu guide links the declaration)

### PUBLIC-F22 Browse the app store
Status: done
Actor: visitor
Screen: App store
Steps:
1. "Apps" in the menu opens the store: the published apps grouped by section (sales, catalogue, people, restaurant, organisation), each with its icon, its summary and "Included in every plan".
2. "Search apps" searches the name and the summary; the section filters (with how many apps each has) combine with the search.
3. The old addresses of the marketplace, the solutions and the modules lead to the store for good.
In: the published catalogue.
Out: nothing saved.
If it fails: without published apps it says "No apps published yet." and is not indexed; if nothing matches, "No app matches your search.", with the way to clear the filters. No app has a price of its own: every plan includes all the apps.
Involved: apps (the catalogue)

### PUBLIC-F23 See an app's page
Status: done
Actor: visitor
Screen: App page
Steps:
1. Pressing an app opens its page on "Overview", with its video if it has one (PUBLIC-F38), its description and, if it needs others, "Required apps", each linked to its page and with its access. In a search engine, the page and its documentation start with the app's summary and end with a different sentence: what ERPlora is, or that it is a step-by-step guide.
2. If the app has documentation, the "Documentation" tab shows it with its diagrams; if it only exists in Spanish, it says so with "This documentation is only available in Spanish.". It does not publish the internal note on which product was taken as the reference (PUBLIC-F07).
3. Each task of the documentation that has short videos shows them under its title, one after another: the same ones the app's help shows next to that task inside the business, in the page's language or, if there are none, in Spanish, with the same player as the page's video (PUBLIC-F38): nothing is asked of YouTube until one is pressed.
4. "Start free" leads to the sign-up (PUBLIC-F11); someone who already has an account goes to their dashboard.
In: the app of the catalogue, its documentation and the videos of its tasks.
Out: nothing saved.
If it fails: an app that does not exist or is not published gives "Page not found"; an app without documentation has no such tab; a task without a video keeps its text, with no gap; offline or without the player, each video behaves as the page's one (PUBLIC-F38).
Involved: apps (the catalogue), accounts (the sign-in)

### PUBLIC-F24 Get the installed app
Status: done
Actor: visitor
Screen: Downloads and The ERPlora app
Steps:
1. "Downloads" in the footer opens "Two free ways to try ERPlora.": "Create your free hub in the cloud", with the devices and users of the Free plan, or "Install the ERPlora app" on the device at the counter.
2. Each platform button leads to its store when its listing is published (Microsoft Store, Google Play) and, if not, to the latest installer (Windows and Linux); Android is only installed from Google Play. The Android card states the minimum Android version the published app declares, Android 7 today, the same one as the devices page (PUBLIC-F39).
3. The app's page tells what it does at the counter and that a hub comes first: "You need a hub before you need the app.".
4. Right under the header, the app's page tells as an advantage, in a single block, that almost no device needs anything installed: «One install runs the whole business.». The advantage comes first: the app goes on the till next to the printers, and the rest of the team opens ERPlora on the phone or tablet they already have and adds it to the home screen, with nothing to download and always up to date. Then, who uses what: any phone, tablet or computer (Android, iPhone, iPad, Mac or PC) comes in through the browser and, on a phone or a tablet, is added to the home screen, where it opens like an app; the app, installed once on the till, prints for the whole business, because what the other devices print comes out through it while it is open; and whoever prefers it on more devices installs it on any Windows, Linux or Android one and it works the same. The block does not start with what the browser cannot do nor uses words that present it as a limitation of the product, and the rest of the page does not repeat it: the Android download card offers the app for a tablet or a phone next to the printers. The Android page, while Google Play has no listing, says that the hub is installed from Chrome's menu and that what is printed comes out through the device that has the app.
In: the Free plan on sale and the stores' listings.
Out: nothing saved.
If it fails: without a Free plan on sale, the card states no limit; a platform without a published version (macOS) is not offered, and the local bridge's address gives "Page not found".
Involved: hubs (the Free plan), PUBLIC-F39 (the recommended devices, which the supported hardware block links to), the Hub (PRINTING-F18 and PRINTING-F22, what the other devices print comes out through the one that has the app; BASE-F132, adding the hub to the home screen)

### PUBLIC-F25 Know which version of the app is published
Status: done
Actor: system
Screen: none
Steps:
1. Each installed app asks erplora.com which version is published.
2. The answer is the version the last release left next to the installers.
In: the version note each release writes.
Out: nothing saved.
If it fails: if that note cannot be read or carries no version, the answer is that it is not known, never an invented number, and the app treats it as could not check.
Involved: none

### PUBLIC-F26 Open a public page from the installed app
Status: done
Actor: visitor
Screen: Legal texts
Steps:
1. In the installed app (and in the account the app opens in the browser), the sign-in screen and the email check screen link the terms and the privacy policy.
2. Pressing one opens the text as an app's viewer does: only the text and the "Back" arrow, without the web's menu, footer or sign-up buttons.
3. The texts that one links open the same way while the app's session lasts; "Back" leads to the app screen that opened it, or to its start if the text was opened alone. "Back" responds from the first moment: pressed before the page has finished loading, it leads to the app's start.
In: which part of the app opens it.
Out: the app mark in that window's session.
If it fails: inside the app the cookie notice does not show and no measurement loads, even if they were accepted on the web; a mark the web does not know is treated as the web.
Involved: hubs (the app's sign-in), accounts (the email check)

### PUBLIC-F27 Reach the demo
Status: done
Actor: visitor
Screen: Demo
Steps:
1. The person presses "Try the demo" on the home page (at the top or in the final call) or in the menu of someone who has not signed in, or opens the demo link they were given: the usual address and the short one open the same screen.
2. They see "Try ERPlora without signing up." and the card "Your own demo hub", with "No account and no card", "A real hub in your browser, nothing to install" and "It ends by itself after 60 minutes".
3. Below are the "Try the demo" button and "Want to keep what you do? Start free: it takes the same minute.".
In: nothing.
Out: nothing saved: opening the screen creates no demo, whether a person, a search engine or a reload opens it.
If it fails: if that browser already has a running demo, the screen offers no other: it says "Your demo is running", how long it has left and "Back to my demo" (PUBLIC-F28).
Involved: none

### PUBLIC-F28 Create the demo and go into it
Status: done
Actor: visitor, system
Screen: Demo
Steps:
1. The person presses "Try the demo".
2. An empty hub is created for that browser, with its own random address starting with "demo-", and it lasts 60 minutes from that moment. It takes a few seconds to be ready: the demo screen says "Preparing your demo…" and "It takes a few seconds and opens by itself when it is ready.", and checks every second whether it is. While ERPlora's staff keeps the platform frozen for a database upgrade, it changes to "Provisioning paused for maintenance" and says it will keep checking automatically; it is neither a failure nor the 30-second timeout, and after the lift it returns to "Preparing your demo…" or opens if it is ready.
3. Once the demo is ready, the screen says "Opening your demo…" and the browser goes into it by itself, as the user "Demo", with no account, password or PIN; without JavaScript, the "Continue" button does the same.
4. If they come back to the demo screen while it lasts, they see "Your demo is running", "It ends in 12 minutes." (whatever is left) and "Back to my demo", which takes them back to the same demo.
5. Pressing again, reloading or opening another tab of the same browser gives back the same demo, and signing in to their erplora.com account afterwards does not lose it.
In: the visitor's language, which the demo opens in.
Out: an empty demo hub with its user "Demo", and in that browser which demo is its own and when it ends.
If it fails: only the browser that asked for it gets in: a demo's link opened in another browser goes back to the demo screen, which offers it one of its own. If the demo cannot be created or opened: PUBLIC-F29, PUBLIC-F31 and PUBLIC-F32.
Involved: the Hub (its registry of hubs creates the demo and opens its session)

### PUBLIC-F29 A demo that could not be opened
Status: done
Actor: visitor
Screen: Demo
Steps:
1. If the hub does not answer or refuses the request, the person comes back to the demo screen and sees "The demo is not available right now." with "Try again".
2. If the demo was created but going in did not work, they see "We could not open your demo. Try again." and "Back to my demo", which takes them to the same demo while it lasts.
3. If the demo is not ready within 30 seconds (or could not be prepared), they see "Your demo is not ready yet. Try again in a moment." and "Try again", which waits for the same demo again.
4. In every case they also have "Start free".
In: nothing.
Out: nothing: a failed try does not stay as that browser's demo, so "Try again" asks for it again.
If it fails: the failure stays in the service's log; the person only sees the message, never a technical error.
Involved: the Hub (its registry of hubs)

### PUBLIC-F30 The demo is switched off
Status: done
Actor: visitor, system
Screen: Demo
Steps:
1. With the demo switched off, whoever opens the demo screen sees "The demo is closed for now. You can start free instead: it takes a minute.".
2. There is only one button, "Start free".
3. Switching it off closes every door at once: pressing the button of a screen opened before, or going back into a demo, creates or opens nothing and leads to this screen.
In: the demo's switch, which the team sets in the deployment.
Out: nothing.
If it fails: switching it off tears nothing down: whoever is already inside their demo carries on until it ends.
Involved: none

### PUBLIC-F31 Every demo is taken
Status: done
Actor: visitor
Screen: Demo
Steps:
1. When as many demos are running as the platform admits, the person sees "The demo is full right now. Try again in a few minutes.".
2. They have "Try again" and "Want to keep what you do? Start free: it takes the same minute.".
In: how many demos are running.
Out: nothing: the try spends no place.
If it fails: places free up as the demos end (PUBLIC-F34).
Involved: the Hub (its registry of hubs counts the running demos)

### PUBLIC-F32 Limit of demos per connection
Status: done
Actor: visitor, system
Screen: Demo
Steps:
1. Every new demo asked for from one connection counts: at most 3 an hour, far below the platform's total, so that nobody can leave the demo full for everyone else.
2. Whoever already has a running demo spends nothing: pressing again, reloading or another tab give them back theirs.
3. Past the limit, the person sees "Too many demos from your network. Please try again in a little while." and only "Start free", with no button to try again.
In: the connection it is asked from.
Out: the count of demos of that connection during the hour.
If it fails: the demos they already started stay theirs until they end.
Involved: none

### PUBLIC-F33 The demo ended
Status: done
Actor: visitor
Screen: Demo
Steps:
1. Whoever comes back to the demo screen when theirs has ended sees, once, "This demo has ended. Start another one.".
2. Whoever goes to the address of an ended demo sees "This demo has ended" with "Create another demo", which brings them to this same screen. If that browser's demo is another one and is still running, the screen offers it: "Your demo is running" and "Back to my demo" (PUBLIC-F28).
3. The screen does not start by itself: "Start another demo" asks for a new one (with the demo switched off it creates nothing, PUBLIC-F30), and "Start free" leads to sign-up.
In: when that browser's demo ends and, when they come from an ended demo's address, what the Hub says of theirs.
Out: the browser forgets its ended demo: the next visit sees the usual screen.
If it fails: a demo may end before its hour (the team retires it); "Back to my demo" finds it out and brings them here. If the Hub does not answer, the browser keeps its demo.
Involved: the Hub (the page of the ended demo)

### PUBLIC-F34 Retire the demos that run out
Status: done
Actor: system
Screen: none
Steps:
1. As soon as its hour has passed, the demo's address answers "This demo has ended", even if nobody has retired it yet.
2. Every minute, the hub retires the demos that ran out: it deletes each one's data (every demo has its own database, which is deleted whole without touching any other business's), the files uploaded inside it (photos, for example) without touching any other business's, their entry codes, their user "Demo" and their access, and marks them retired; a failure in one does not stop the others.
3. A demo that was still being prepared when it ended is retired all the same, without finishing its preparation.
4. After a few days, the retired address stops existing altogether.
In: the demos whose hour has passed.
Out: the retired demo, without its data or its files, with no user and no way in.
If it fails: if retiring one fails, also when the store does not delete its files, it does not count as retired and it is tried again later, with a longer wait each time; meanwhile its address already says it has ended.
Involved: the Hub (its registry of hubs and its background process)

### PUBLIC-F35 From the demo to a real account
Status: done
Actor: visitor
Screen: Demo
Steps:
1. In any state of the demo screen the person has "Start free".
2. They reach the same erplora.com entrance as the other "Start free" buttons (PUBLIC-F11), where the account and its business are created like anybody's.
In: nothing.
Out: nothing of the demo goes to the account: the business is born empty, as the screen warns: "The demo hub is yours for 60 minutes; no account, no card. Everything you type disappears when it ends.".
If it fails: their demo keeps running until it ends, even once they have an account.
Involved: accounts (the entrance), hubs (the business sign-up)

### PUBLIC-F37 The demo does not count as a business
Status: done
Actor: system
Screen: none
Steps:
1. A demo is nobody's business: erplora.com keeps none, so it does not show in the list of businesses, nor in the plans, billing, invoices or usage.
2. Its address prefix, "demo-", is reserved: no customer may call their business that, and a name such as "Demo Bar" proposes "demobar".
3. A demo never connects to the real tax agency.
In: nothing.
Out: nothing.
If it fails: choosing by hand an address that starts with "demo-" is refused with "This address is reserved. Choose another one.".
Involved: hubs (the business's address), the Hub (VERIFACTU, the demo always in testing)

### PUBLIC-F38 Watch an app's video on its page
Status: done
Actor: visitor
Screen: App page
Steps:
1. "Overview" starts with the app's video, if it has one: a poster with "How", its name and "works", the play button and, below, "The video loads from YouTube when you tap it.". It is the same video and the same player that the help of that app shows inside the business.
2. Until the person presses it, the page asks YouTube and Google for nothing.
3. Pressing it plays it on the page itself, with the captions in the language of the page and the full screen; the player's logo and title open YouTube in another tab.
In: the video the app has in the language of the page or, if it has none, the one it has in Spanish.
Out: nothing saved on erplora.com; YouTube's player keeps its settings in the person's browser, only if they press it.
If it fails: an app without a video starts with its description, with no gap; offline, the poster says "Offline: the video is not available"; if the player does not load, a link with the video's name stays and opens it on YouTube in another tab.
Involved: apps (each app's video in the catalogue, APPS-F01), the Hub (BASE-F115, the help that shows the same video)

### PUBLIC-F39 Know which tablet, phone or computer, printer and cash drawer to buy
Status: done
Actor: visitor
Screen: Devices
Steps:
1. The Devices entry of the menu, between Apps and Pricing, and the one in the Product column of the footer open a page that names the devices ERPlora works with as they come from the shop. The supported hardware block of the app page (PUBLIC-F24) links to it.
2. At the top, next to the title, the photo of the kit (step 3). Below, seven blocks: tablets, the ERPlora dock, phone, computer, receipt printers, cash drawer and remote support. A device only appears once it has been checked to work with nothing else needed; until then, it is not named. We do not sell tablets, printers or drawers: the page names them and links the shops.
3. The photo of the kit is the point of sale as we use it: a 14-inch tablet on the ERPlora dock, an iggual receipt printer and an iggual cash drawer, on a transparent background. On a wide screen it goes beside the title and on a phone, under it; its alternative text describes it in the language of the page, and it looks just as good with the light theme as with the dark one.
4. Tablets: any one with Android 7 or later and Google Play works, the same minimum as the Google Play app (step 6), and the sentence under the title says there is no closed list of compatible ones. Below, a single group, «Recommended: the ones we use», with the models we work with, each with its screen size and «8 GB of RAM or more»: the TECLAST T70 (14 inches) and the Lenovo Idea Tab Plus (12.1 inches).
5. The ERPlora dock: the stand in the photo, designed and made by us for ERPlora, which nobody else sells. A card with its name, the label «Available soon», its pictures and its price, €45 + VAT; like every price on the website, it excludes VAT, and under it goes the same VAT note that goes with the prices of the plans. There are two pictures, on a transparent background and whole: the dock in three-quarter view, large, and beside it, smaller, the base from underneath with its magnets. Until there are photos of the printed dock they are drawings of its 3D model, in the matte black of the print and with the nickel-plated magnets in place, and their alternative text, in the language of the page, says so («Render of the ERPlora dock with its magnets»); the page says it in no other text. They look just as good with the light theme as with the dark one. While it is not on sale it has no buy button and no shop links.
6. Phone: any one with an up-to-date browser works, Android or iPhone, with no models and no shopping links. The sentence under the title says that waiters and the rest of the team use their own phone, that ERPlora works fully on a phone and that adding it to the home screen from the browser is recommended. Two cards explain it with their numbered steps, each with its icon and the names of the options as Google Chrome's and Apple's official help write them: «On Android (Chrome)»: open your hub in Chrome (in the hub's side menu, «Open on your phone» shows the code to scan, BASE-F132); tap «More» (⋮), to the right of the address bar; tap «Install and create shortcut»; tap «Install». «On iPhone (Safari)»: open your hub in Safari (the same code); tap the «Page Menu» button (⋯), then «Share» (with the tabs at the bottom or top, the Share button); tap «Add to Home Screen»; turn on «Open as Web App»; tap «Add». Both end with what is left: ERPlora on the home screen, which opens full screen, like an app. A step that has a screenshot of the phone shows it under its text; with no screenshot, the step is its icon and its text, with no gap. A third card, «The ERPlora app», is for the device that prints: it asks for Android 7 or later and Google Play, the minimum the app declares, and says that a second device with no printer of its own does not need the app, because its receipts print on the printer of the device that has the app open. It links to the Android download of the app page (PUBLIC-F24), which leads to the app in Google Play; the button reads «Get it on Google Play» once the listing is published and «Coming to Google Play» while it is not, as on the app page. It promises no printing from the iPhone, which has no app.
7. Computer: any one with Windows 10 or later works, with no models and no shopping links. Its card links to the Windows download of the app page (PUBLIC-F24), which leads to the app in Microsoft Store; the button reads «Get it from Microsoft Store» only once the store listing is published, as on the app page.
8. Receipt printers, in two groups, in this order, and all of them sold on Amazon.es. Under recommended, «plug them in and they work», are the ones with a cable that, according to their manufacturer's manual, come out of the box taking their address from the router on their own and speak ESC/POS over the network: Epson TM-T20IV Ethernet, Epson TM-m30III and Citizen CT-E351 Ethernet. We have not tested them, and the sentence of the group says so («according to their manufacturer») and tells their limit: if the router changes the address of one, the app does not find it again on its own (it only follows the iggual ones by their MAC), so it has to be searched for again in the app or its address reserved in the router. Under compatible, «the ERPlora app sets them up», are the iggual ones, tested by us: the ones with a cable (TP8002, TP7001 with RJ45 and TP9000), which the app gets ready from its network printer set-up button, and the TP EASY 80 WiFi, for wherever a cable does not reach, to which the app gives the business's WiFi from the tablet; the sentence of the group says no computer is needed. No printer with WiFi plugs in and works, because all of them need a step to receive the password. Left out are the Epson TM-m50II, which the Amazon.es search does not return; the Epson TM-T88VII, until it is tested, because it prints 512 dots wide and the app draws the 80 mm receipt at 576; and the Epson TM-m30III WiFi, until it is tested on a printer that the app gives it the WiFi.
9. Next to the printers, a general sentence: any 80 mm printer with ESC/POS over the network (port 9100) that takes its address from the router on its own works, and a cable is recommended. The ones that need a computer to be set up and the ones that do not speak ESC/POS are not listed.
10. Cash drawer: the sentence of the block explains what to look at when choosing one: the drawer has no power of its own and the printer opens it through the RJ11 or RJ12 cable; in a drawer of another brand, its opening voltage (12 V or 24 V) must match that of the printer's drawer port, and the printers on the page give 24 V. A drawer goes in only once it has been confirmed to match a printer on the list, by connector and by voltage. Under compatible according to the manufacturer is the iggual IRON range, in a single card with the shopping links of the range (step 11), not to iggual's website, which does not sell to the public: the sentence of its group says they work with both 12 V and 24 V drawer ports and with every iggual printer on the page, as iggual confirms in writing (their solenoid takes 12 V and 24 V).
11. Each tablet, each printer and the range of drawers has shopping links to the shop's search with its exact name, never to a product page: Amazon.es for all of them, and PcComponentes and AliExpress only for the ones they return. Today PcComponentes returns the Lenovo Idea Tab Plus, the printers and the iggual IRON drawers, and AliExpress, the Lenovo Idea Tab Plus, the iggual TP8002 and the iggual TP9000; neither returns the TECLAST T70. If a shop does not return it searching its name, it is searched by its brand and the manufacturer's reference: the iggual TP EASY 80 WiFi, which Amazon.es only returns that way, is searched as `iggual IGG319321`. Before a tablet, a printer or a drawer is published, a person opens each search in their browser and checks that it returns it on sale, because Amazon does not let it be checked automatically. They are links with no affiliation and they open in another tab. If a shop's search does not return the model, that link is not added.
12. Remote support: on the tablet, a WhatsApp video call with the screen shared, with the link to the web's support WhatsApp; on a Windows computer, Microsoft Quick Assist and Chrome Remote Desktop, with their official links. Sharing the screen is promised only once it has been checked on an Android tablet; if it cannot be done, the page says the team guides the person over WhatsApp.
In: nothing; the page reads no data.
Out: nothing saved on erplora.com; the links lead to the shop or to the support tool.
If it fails: nothing to fail on erplora.com; if the photo does not load, its alternative text stays. A shop that renames a model makes its search miss it, and then that link is corrected or removed.
Involved: PUBLIC-F24 (the app page links here, and the phone and computer blocks link to its Android and Windows downloads), PUBLIC-F18 (the support WhatsApp), the Hub (PRINTING-F25, the app gets the network printer ready with no computer; PRINTING-F22 and PRINTING-F18, a device with no receipt printer of its own prints on the business's one, which the device with the app open brings out; BASE-F132, keeping the hub on the phone's home screen)

### PUBLIC-F40 Read the guides for choosing a POS or an ERP
Status: done
Actor: visitor
Screen: Guides
Steps:
1. From the home (PUBLIC-F01) or the Company column of the footer, "Guides" opens "Guides for choosing your POS and ERP." with a card per guide: its title, which is the question a buyer would ask, and its summary. Today there are fifteen: what VeriFactu is and what a bar, a restaurant or a salon has to do; how to choose a POS for a bar or restaurant; how to choose software for a hair salon; what a modular ERP is and when it suits a small business; what an AI assistant inside an ERP does; how to compare POS systems for hospitality; whether there is a free POS for a bar that complies with VeriFactu; what alternatives to Revo and Ágora a bar or a restaurant has; what alternatives to Booksy and Fresha a hair salon has; what alternative to Holded there is when a POS is needed; what software a fast food or takeaway place needs; whether an app can work as the cash register of a bar; whether a restaurant needs an ERP or a POS is enough; how to take online bookings in a barbershop and charge in the same program; and how to handle time tracking in a bar or a restaurant.
2. Tapping a card opens the guide: the title and the summary at the top, the date of its last update and that it is written by the team that makes ERPlora, its sections with the question as their title, a final section with what ERPlora does and its frequently asked questions; at the bottom, "All guides" goes back to the index and the closing call leads to starting free.
3. About ERPlora, a guide only tells what the product does today and writes no count of apps, nor the devices, the users or the price of a plan: it links the pricing page. About the rules, only what the Tax Agency or the BOE say, linked in its sources; the VeriFactu guide gives the deadline the Tax Agency publishes today. The guide on a free POS for a bar says what does not work for a counter (the Tax Agency's free application issues no tickets), what is paid anyway even if the software is free and what to ask of any software, without naming products of others. The comparison names and scores no product of others: it gives the criteria, what to ask each provider and ERPlora's answers with the date they were checked, and says that it is written by the maker of ERPlora. A guide of alternatives does name the other products: it says when each one suits the reader better, links its official pricing page and what its maker publishes about VeriFactu, and copies no price or commission. The five that answer a specific search (fast food, the cash register, the restaurant ERP, online booking in a barbershop and time tracking) carry the words of that search in their Spanish address, their title and their first paragraph; they link the page of every app they name, the page of their business type and the neighbouring guides, and each of their sources says the day it was read. The time tracking one cites article 34 of the Workers' Statute and the Royal Decree-law that added the working time record.
4. Each guide has its address in English and in Spanish, with the words of each language, and reads entirely in the language of its address.
In: the guides published with the web, in English and in Spanish.
Out: nothing saved.
If it fails: an address of a guide that does not exist shows the public web's "Page not found", never the panel. The guides are indexed (PUBLIC-F14), unlike the help.
Involved: PUBLIC-F14 (sitemap, summary for assistants and structured data), PUBLIC-F21 (the VeriFactu guide links the responsible declaration), PUBLIC-F02 (the guides link the plans and prices), PUBLIC-F39 (the POS guides link the devices)
