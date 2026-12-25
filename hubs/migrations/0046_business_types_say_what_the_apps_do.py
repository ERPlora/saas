"""Data: the business types already in the database describe only what the apps do, in whole phrases.

The description is the small print of the type's public page. Many promised what no app does (a dental chart, a channel
manager, a self-order kiosk) or were written in clipped words («agenda citas, ficha fórmulas»). A type with nothing of
its own to say has none, and its page paints no small print. Every deploy runs ``seed_taxonomy`` without ``--update``, so
the rows production already has keep the old ones until this migration rewrites them. What staff changed in the admin is
kept, language by language.

Reverse: each row goes back to its first description, unless staff changed it since.
"""

from django.db import migrations
from django.utils import timezone

#: field -> code -> (what production was seeded with, what ``hubs/data/taxonomy.json`` writes now).
DESCRIPTIONS = {
    "description_en": {
        "auto_services": (
            (
                "Auto services center for ITV inspections, tire changes, car wash, or quick-service with appointments"
                " and fast turnaround"
            ),
            (
                "Auto services center with an appointment book, online booking, checkout at the point of sale, and "
                "stock of tires and other products"
            ),
        ),
        "car_dealership": (
            (
                "Car dealership with vehicle inventory, financing management, test drives, trade-ins, after-sales "
                "service, and manufacturer reporting"
            ),
            (
                "Car dealership with customer records, appointments, quotes that turn into invoices, and tasks for "
                "the sales team"
            ),
        ),
        "car_rental": (
            (
                "Car rental company with fleet management, reservation system, damage tracking, insurance management,"
                " and online booking"
            ),
            "",
        ),
        "car_repair": (
            (
                "Car repair garage with vehicle records, repair orders, parts inventory, ITV reminders, and customer "
                "notification"
            ),
            (
                "Car repair shop with an appointment book, quotes that turn into invoices, spare parts stock, and "
                "customer records with your own fields for the vehicle's details"
            ),
        ),
        "cleaning_company": (
            (
                "Cleaning company with recurring contracts, team routes, material consumption tracking, checklists, "
                "and client satisfaction"
            ),
            "Cleaning company with quotes and invoices, tasks shared out among the team, time tracking, and expenses",
        ),
        "construction_company": (
            (
                "Construction company with project budgets, certifications, subcontractor management, safety "
                "compliance, and cost tracking"
            ),
            (
                "Construction company with quotes that turn into invoices, tasks grouped by project, time tracking, "
                "and supplier expenses"
            ),
        ),
        "home_services": (
            (
                "Home services company (plumbing, electrical, painting) with work orders, field technicians, mobile "
                "inventory, and customer scheduling"
            ),
            (
                "Home services company (plumbing, electrical, painting) with an appointment book, quotes that turn "
                "into invoices, stock of materials, and tasks for the team"
            ),
        ),
        "installer": (
            (
                "Installer company for plumbing, electrical, or HVAC with work orders, mobile stock, maintenance "
                "contracts, and field invoicing"
            ),
            (
                "Installation company with quotes that turn into invoices, an appointment book, stock of materials, "
                "and tasks for each technician"
            ),
        ),
        "maintenance_company": (
            (
                "Maintenance and technical service company with SLA contracts, tickets, technician dispatch, van "
                "inventory, and work reports"
            ),
            (
                "Maintenance company with visits booked at regular intervals, tasks for each technician, stock of "
                "spare parts, and invoicing"
            ),
        ),
        "driving_school": (
            (
                "Driving school with practical lesson scheduling, theory management, exam tracking, fleet management,"
                " and instructor assignments"
            ),
            (
                "Driving school with a book of driving lessons by instructor, online booking, lesson packages, and "
                "invoicing"
            ),
        ),
        "online_courses": (
            (
                "Online learning platform with course creation, student management, subscriptions, certifications, "
                "and live sessions"
            ),
            "",
        ),
        "school": (
            (
                "School or academy with student enrollment, class schedules, teacher management, attendance tracking,"
                " and parent portal"
            ),
            "",
        ),
        "training_center": (
            (
                "Training or vocational center with course catalog, student enrollment, certifications, blended "
                "learning, and company billing"
            ),
            (
                "Training center with quotes and invoices for companies, time tracking for the teachers, and tasks "
                "for the team"
            ),
        ),
        "clinic": (
            (
                "Medical clinic with patient records, appointment scheduling, doctor management, prescriptions, and "
                "insurance billing"
            ),
            (
                "Medical clinic with an appointment book by professional, online booking, the team's shifts and "
                "absences, and invoicing"
            ),
        ),
        "dental_clinic": (
            (
                "Dental clinic with patient odontogram, treatment plans, appointment scheduling, consent forms, and "
                "insurance billing"
            ),
            (
                "Dental clinic with an appointment book by professional, online booking, quotes that turn into "
                "invoices, and stock of materials"
            ),
        ),
        "medical_lab": (
            (
                "Medical laboratory with sample tracking, test catalog, results reporting, patient notifications, and"
                " insurance billing"
            ),
            "",
        ),
        "psychology": (
            (
                "Psychology practice or coaching center with encrypted session notes, session packages, video "
                "consultation, and progress tracking"
            ),
            (
                "Psychology or coaching practice with an appointment book, repeating appointments, online booking, "
                "session packages, and invoicing"
            ),
        ),
        "bakery": (
            (
                "Bakery or pastry shop with workshop production, BOM/recipes, daily production runs, custom orders, "
                "expiration tracking, and batch/lot management"
            ),
            (
                "Bakery or pastry shop with counter sales by the piece or by weight, online orders for pickup, the "
                "allergens of each product, and stock control"
            ),
        ),
        "catering": (
            (
                "Catering and event services with per-event budgets, BOM recipes, production orders, temporary staff,"
                " and event tracking"
            ),
            (
                "Catering business with quotes for each event that turn into invoices, set menus at a fixed price, "
                "the allergens of each dish, and expenses"
            ),
        ),
        "fast_food": (
            (
                "Fast food restaurant with self-order kiosk, kitchen display system, order-by-number workflow, "
                "delivery integration, and combo meals"
            ),
            (
                "Fast food restaurant with combo meals at a fixed price, extras, a kitchen screen, and online orders "
                "for pickup or delivery"
            ),
        ),
        "food_delivery": (
            (
                "Ghost kitchen or delivery-only food business with online ordering, delivery routes, and multi-"
                "platform integration"
            ),
            (
                "Takeaway and delivery kitchen with online orders, delivery zones, a kitchen screen, and set menus at"
                " a fixed price"
            ),
        ),
        "food_truck": (
            "Mobile food truck with reduced menu, mobile payments, and offline-priority operation",
            (
                "Food truck with a point of sale on the phone or the tablet, cash and card payments, combo meals, and"
                " online orders for pickup"
            ),
        ),
        "ice_cream_shop": (
            "Ice cream shop with sales by weight or scoop, combo offers, and seasonal flavor management",
            (
                "Ice cream shop with sales by the scoop or by weight, extras, combos, and flavors you put on sale and"
                " take off with the season"
            ),
        ),
        "pizzeria": (
            (
                "Pizza restaurant with wood-fired or electric oven, dough preparation, pizza-by-slice or whole, "
                "delivery and takeaway focus"
            ),
            (
                "Pizzeria with extras for each pizza, tables, orders sent to the kitchen, and online orders for "
                "pickup or delivery"
            ),
        ),
        "hostel": (
            (
                "Hostel with dormitory beds and private rooms, online booking, shared facilities management, and "
                "budget travelers focus"
            ),
            "",
        ),
        "hotel": (
            (
                "Full-service hotel with room management, reservations, check-in/check-out, housekeeping, restaurant,"
                " and billing"
            ),
            (
                "Hotel with a point of sale for its restaurant and its bar, table reservations, orders sent to the "
                "kitchen, and invoicing"
            ),
        ),
        "tour_operator": (
            (
                "Tour operator with activity catalog, group bookings, guides management, transport coordination, and "
                "multi-language support"
            ),
            "",
        ),
        "travel_agency": (
            (
                "Travel agency with package management, supplier bookings, customer itineraries, visa tracking, and "
                "commission management"
            ),
            "",
        ),
        "vacation_rental": (
            (
                "Vacation rental property with availability calendar, channel manager, cleaning coordination, owner "
                "reporting, and guest communications"
            ),
            "",
        ),
        "delivery_services": (
            (
                "Last-mile delivery service with order tracking, courier management, proof of delivery, returns "
                "handling, and client portal"
            ),
            "",
        ),
        "logistics_company": (
            (
                "Logistics and distribution company with shipment tracking, route optimization, fleet management, "
                "warehouse operations, and client billing"
            ),
            "",
        ),
        "transport_company": (
            (
                "Transportation company with vehicle fleet management, driver scheduling, route planning, fuel "
                "tracking, and client invoicing"
            ),
            "",
        ),
        "warehouse": (
            (
                "Warehousing and storage facility with location management, stock control, inbound/outbound "
                "operations, and client billing"
            ),
            "",
        ),
        "assembly": (
            (
                "Assembly line operation with multi-level BOM, work orders, serial number tracking, quality "
                "inspections, and production scheduling"
            ),
            "",
        ),
        "carpentry": (
            (
                "Carpentry or woodworking workshop with custom quotes, BOM/cutting lists, production orders, "
                "finishing tracking, and delivery"
            ),
            (
                "Carpentry workshop with made-to-measure quotes that turn into invoices, stock of materials, tasks "
                "grouped by project, and expenses"
            ),
        ),
        "food_workshop": (
            (
                "Artisan food production workshop with recipes BOM, production orders, quality control, lot "
                "traceability, and B2B distribution"
            ),
            (
                "Artisan food workshop with sales orders from other businesses, price lists by customer group, sales "
                "by the piece or by weight, stock, and invoicing"
            ),
        ),
        "manufacturing": (
            "Manufacturing or factory with bills of materials, work orders, MRP, quality control, and cost tracking",
            "",
        ),
        "barber_shop": (
            "Barbershop with walk-in queue, express services",
            (
                "Barbershop with an appointment book by professional, online booking, team commissions, and product "
                "sales"
            ),
        ),
        "beauty_center": (
            "Beauty center with cabin scheduling, session packages, consent forms",
            (
                "Beauty center with an appointment book by professional, online booking, session packages, and "
                "product sales"
            ),
        ),
        "gym": (
            "Gym with memberships, recurring fees, access control, class booking",
            (
                "Gym with an appointment book for personal training, session packages, product sales, and time "
                "tracking for the team"
            ),
        ),
        "hair_salon": (
            "Hair salon with appointments, client formulas, commissions, product sales",
            (
                "Hair salon with an appointment book, online booking, customer records with their notes and visits, "
                "team commissions, and product sales"
            ),
        ),
        "massage_therapy": (
            (
                "Massage therapy center with appointment scheduling, therapist management, session packages, and "
                "client health records"
            ),
            (
                "Massage therapy center with an appointment book by therapist, online booking, session packages, and "
                "customer records with their visits"
            ),
        ),
        "physiotherapy": (
            "Physiotherapy with evolution records, session packages, therapist scheduling",
            (
                "Physiotherapy clinic with an appointment book by physiotherapist, repeating appointments, online "
                "booking, and session packages"
            ),
        ),
        "spa": (
            "Spa with circuits, online booking, combined packages",
            "Spa with online booking, an appointment book by professional, session packages, and product sales",
        ),
        "tattoo_studio": (
            "Tattoo studio with portfolio, mandatory consent, design quotes",
            (
                "Tattoo studio with an appointment book by artist, design quotes, customer records, and a website "
                "with a gallery of your work"
            ),
        ),
        "vet_clinic": (
            (
                "Veterinary clinic with patient records, appointment scheduling, medication inventory, clinical "
                "history, and integrated billing"
            ),
            (
                "Veterinary clinic with an appointment book by professional, online booking, product sales with stock"
                " control, and invoicing"
            ),
        ),
        "accounting_firm": (
            (
                "Accounting or tax advisory firm with fiscal calendar, multi-client management, client portal, and "
                "regulatory compliance"
            ),
            (
                "Accounting firm with an appointment book, customer records, team tasks with a due date, quotes, and "
                "invoices"
            ),
        ),
        "consulting": (
            (
                "Consulting or advisory firm with timesheet, hourly billing, project management, CRM pipeline, and "
                "contract management"
            ),
            (
                "Consulting firm with quotes that turn into invoices, tasks grouped by project, customer records, and"
                " expenses"
            ),
        ),
        "it_services": (
            (
                "IT services company with helpdesk tickets, SLA contracts, project management, license tracking, and "
                "recurring billing"
            ),
            (
                "IT services company with quotes and invoices, tasks grouped by project, equipment stock, and "
                "customer records"
            ),
        ),
        "law_firm": (
            (
                "Law firm with case management, legal timesheet, court deadlines, document management, and client "
                "billing"
            ),
            (
                "Law firm with an appointment book, tasks with a due date for the team, quotes that turn into "
                "invoices, and customer records"
            ),
        ),
        "marketing_agency": (
            (
                "Marketing or advertising agency with creative project management, briefings, timesheet, freelancer "
                "management, and client reporting"
            ),
            (
                "Marketing or advertising agency with tasks grouped by project, quotes that turn into invoices, time "
                "tracking, and supplier expenses"
            ),
        ),
        "property_management": (
            (
                "Property management company with tenant management, rent collection, maintenance tracking, owner "
                "reporting, and lease management"
            ),
            (
                "Property management company with invoicing, tasks with a due date and someone in charge, customer "
                "records, and expenses"
            ),
        ),
        "real_estate_agency": (
            (
                "Real estate agency with property listings, client matching, visit scheduling, contract management, "
                "and commission tracking"
            ),
            (
                "Real estate agency with a book of viewings by agent, customer records, tasks for the team, and "
                "invoicing"
            ),
        ),
        "vacation_rental_mgmt": (
            (
                "Vacation rental management company managing multiple properties with channel manager, cleaning "
                "coordination, owner payouts, and guest services"
            ),
            "",
        ),
        "butcher_shop": (
            "Butcher with mandatory lot traceability, butchering, scale, allergens",
            (
                "Butcher shop with sales by weight, the allergens of each product, online orders for pickup, and "
                "stock and shrinkage control"
            ),
        ),
        "electronics_retail": (
            (
                "Electronics or IT store with serial number tracking, warranties, technical service, trade-in, and "
                "financing"
            ),
            (
                "Electronics or IT store with a point of sale, stock control, barcode labels, appointments for "
                "technical service, and quotes"
            ),
        ),
        "fashion_retail": (
            "Fashion or clothing store with size/color variants, season collections, markdowns, and loyalty programs",
            "Clothing store with a point of sale, discounts at checkout, refunds, stock control, and barcode labels",
        ),
        "fruit_shop": (
            "Fresh produce with scale, weight/unit sales, variable pricing, shrinkage",
            (
                "Fruit and vegetable shop with sales by the piece or by weight, open-price sales, and stock and "
                "shrinkage control"
            ),
        ),
        "pet_shop": (
            "Pet store with pet profiles, food subscriptions, weight sales, grooming",
            (
                "Pet store with a point of sale, sales by weight, stock control, and an appointment book with online "
                "booking for dog grooming"
            ),
        ),
        "pharmacy": (
            (
                "Pharmacy or parapharmacy with controlled substance tracking, batch/lot control, expiry dates, "
                "patient records, and compliance"
            ),
            (
                "Pharmacy or parapharmacy with a point of sale, stock that goes down with each sale, a view of the "
                "products running low, and customer records"
            ),
        ),
        "supermarket": (
            (
                "Supermarket or grocery store with large catalog, barcode scanning, scale integration, expiry "
                "tracking, and loyalty programs"
            ),
            (
                "Supermarket or grocery store with a point of sale, products imported from Excel, sales by weight, "
                "barcode labels, and a view of the products running low"
            ),
        ),
        "tobacco_shop": (
            "Tobacconist with regulated prices, lottery commission, tobacco stock control",
            (
                "Tobacco shop with a point of sale, products by category, a view of the products running low, and a "
                "cash count for each shift"
            ),
        ),
    },
    "description_es": {
        "auto_services": (
            (
                "Centro de servicios de automoción para inspecciones, cambio de neumáticos, lavado de coches con "
                "citas y flujo de trabajo rápido"
            ),
            (
                "Centro de servicios de automoción con agenda de citas, reservas online, cobro en el TPV y stock de "
                "neumáticos y otros productos"
            ),
        ),
        "car_dealership": (
            (
                "Concesionario con inventario de vehículos, gestión de financiación, pruebas de conducción, vehículos"
                " de intercambio e informes fabricante"
            ),
            (
                "Concesionario con fichas de clientes, citas, presupuestos que se convierten en factura y tareas para"
                " el equipo comercial"
            ),
        ),
        "car_rental": (
            (
                "Empresa de alquiler de vehículos con gestión de flota, sistema de reservas, seguimiento de daños, "
                "seguros y reserva online"
            ),
            "",
        ),
        "car_repair": (
            (
                "Taller mecánico con ficha de vehículo, órdenes de reparación, inventario de recambios, recordatorio "
                "ITV y notificaciones al cliente"
            ),
            (
                "Taller mecánico con agenda de citas, presupuestos que se convierten en factura, stock de recambios y"
                " fichas de clientes con campos propios para los datos del vehículo"
            ),
        ),
        "cleaning_company": (
            "Limpieza con contratos recurrentes, rutas, material, checklists",
            (
                "Empresa de limpieza con presupuestos y facturas, tareas repartidas entre el equipo, control horario "
                "y gastos"
            ),
        ),
        "construction_company": (
            "Constructora con presupuestos obra, certificaciones, subcontratas, PRL",
            (
                "Constructora con presupuestos que se convierten en factura, tareas agrupadas por obra, control "
                "horario y gastos de proveedores"
            ),
        ),
        "home_services": (
            (
                "Empresa de servicios del hogar (fontanería, electricidad, pintura) con partes de trabajo, técnicos "
                "en campo, stock móvil y agenda"
            ),
            (
                "Empresa de servicios del hogar (fontanería, electricidad, pintura) con agenda de citas, presupuestos"
                " que se convierten en factura, stock de materiales y tareas para el equipo"
            ),
        ),
        "installer": (
            "Instalador con avisos, partes trabajo, furgoneta-almacén, contratos",
            (
                "Empresa de instalaciones con presupuestos que se convierten en factura, agenda de citas, stock de "
                "materiales y tareas para cada técnico"
            ),
        ),
        "maintenance_company": (
            "Mantenimiento con contratos SLA, tickets, técnicos, furgoneta-almacén",
            (
                "Empresa de mantenimiento con citas periódicas, tareas para cada técnico, stock de repuestos y "
                "facturación"
            ),
        ),
        "driving_school": (
            "Autoescuela con agenda prácticas, teórico/práctico, exámenes, flota",
            "Autoescuela con agenda de clases prácticas por profesor, reservas online, bonos de clases y facturación",
        ),
        "online_courses": (
            (
                "Plataforma de cursos online con creación de cursos, gestión de alumnos, suscripciones, "
                "certificaciones y sesiones en directo"
            ),
            "",
        ),
        "school": (
            (
                "Colegio o academia con matriculación de alumnos, horarios de clases, gestión de profesores, control "
                "asistencia y portal padres"
            ),
            "",
        ),
        "training_center": (
            (
                "Centro de formación con catálogo de cursos, matriculación, certificaciones, modalidad mixta y "
                "facturación a empresas"
            ),
            (
                "Centro de formación con presupuestos y facturas para empresas, control horario del profesorado y "
                "tareas para el equipo"
            ),
        ),
        "clinic": (
            (
                "Clínica médica con historial clínico, agenda de citas, gestión de médicos, recetas y facturación "
                "aseguradora"
            ),
            (
                "Clínica médica con agenda de citas por profesional, reservas online, turnos y ausencias del equipo, "
                "y facturación"
            ),
        ),
        "dental_clinic": (
            (
                "Clínica dental con odontograma, planes de tratamiento, agenda de citas, consentimientos y "
                "facturación aseguradora"
            ),
            (
                "Clínica dental con agenda de citas por profesional, reservas online, presupuestos que se convierten "
                "en factura y stock de materiales"
            ),
        ),
        "medical_lab": (
            (
                "Laboratorio clínico con seguimiento de muestras, catálogo de pruebas, informe de resultados, "
                "notificaciones y facturación"
            ),
            "",
        ),
        "psychology": (
            "Psicología con notas cifradas, bonos, videoconsulta",
            (
                "Consulta de psicología o coaching con agenda de citas, citas periódicas, reservas online, bonos de "
                "sesiones y facturación"
            ),
        ),
        "bakery": (
            (
                "Panadería o pastelería con obrador, BOM/recetas, producción diaria, encargos, control de caducidad y"
                " gestión de lotes"
            ),
            (
                "Panadería o pastelería con venta en mostrador por unidades o al peso, encargos online para recoger, "
                "alérgenos de cada producto y control de stock"
            ),
        ),
        "catering": (
            (
                "Catering con presupuestos por evento, recetas BOM, órdenes de producción, personal eventual, "
                "inventario y facturación por evento"
            ),
            (
                "Empresa de catering con presupuestos para cada evento que se convierten en factura, menús a precio "
                "cerrado, alérgenos de cada plato y gastos"
            ),
        ),
        "fast_food": (
            (
                "Restaurante de comida rápida con kiosco de auto-pedido, KDS, pedidos por número, integración con "
                "delivery y combos"
            ),
            (
                "Restaurante de comida rápida con combos a precio cerrado, suplementos, pantalla de cocina y pedidos "
                "online para recoger o a domicilio"
            ),
        ),
        "food_delivery": (
            (
                "Cocina fantasma o servicio de comida a domicilio con pedidos online, rutas de entrega e integración "
                "multi-plataforma"
            ),
            (
                "Cocina para llevar y a domicilio con pedidos online, zonas de reparto, pantalla de cocina y menús a "
                "precio cerrado"
            ),
        ),
        "food_truck": (
            "Food truck móvil con menú reducido, pagos móviles y operación con prioridad offline",
            (
                "Food truck con TPV en el móvil o en la tableta, cobro en efectivo y con tarjeta, combos y pedidos "
                "online para recoger"
            ),
        ),
        "ice_cream_shop": (
            "Heladería con venta por peso o bola, combos y gestión de sabores por temporada",
            (
                "Heladería con venta por bolas o al peso, suplementos, combos y sabores que pones a la venta y "
                "retiras según la temporada"
            ),
        ),
        "pizzeria": (
            (
                "Pizzería con horno de leña o eléctrico, preparación de masa, pizza por porción o entera, enfoque en "
                "reparto y para llevar"
            ),
            (
                "Pizzería con suplementos para cada pizza, mesas, comandas a cocina y pedidos online para recoger o a"
                " domicilio"
            ),
        ),
        "hostel": (
            (
                "Hostel con camas en dormitorio y habitaciones privadas, reserva online, instalaciones compartidas y "
                "precio económico"
            ),
            "",
        ),
        "hotel": (
            "Hotel con gestión de habitaciones, reservas, check-in/out, housekeeping, restaurante y facturación",
            "Hotel con TPV para su restaurante y su bar, reservas de mesa, comandas a cocina y facturación",
        ),
        "tour_operator": (
            (
                "Operador turístico con catálogo de actividades, reservas grupales, gestión de guías, coordinación "
                "transporte y multiidioma"
            ),
            "",
        ),
        "travel_agency": (
            (
                "Agencia de viajes con gestión de paquetes, reservas proveedor, itinerarios cliente, gestión "
                "comisiones y ventas online"
            ),
            "",
        ),
        "vacation_rental": (
            (
                "Apartamento turístico con calendario de disponibilidad, channel manager, coordinación limpieza, "
                "informe propietario y comunicación con huéspedes"
            ),
            "",
        ),
        "delivery_services": (
            (
                "Servicio de mensajería de última milla con seguimiento de pedidos, gestión de repartidores, "
                "confirmación de entrega y devolución"
            ),
            "",
        ),
        "logistics_company": (
            (
                "Empresa de logística y distribución con seguimiento de envíos, optimización de rutas, gestión de "
                "flota, almacén y facturación"
            ),
            "",
        ),
        "transport_company": (
            (
                "Empresa de transporte con gestión de flota, asignación de conductores, planificación de rutas, "
                "control de combustible y facturación"
            ),
            "",
        ),
        "warehouse": (
            (
                "Almacén con gestión de ubicaciones, control de stock, operaciones de entrada/salida, trazabilidad y "
                "facturación a clientes"
            ),
            "",
        ),
        "assembly": (
            (
                "Línea de montaje con BOM multi-nivel, órdenes de trabajo, trazabilidad por número de serie, "
                "inspecciones de calidad y planificación"
            ),
            "",
        ),
        "carpentry": (
            "Carpintería con presupuestos medida, BOM/despiece, producción",
            (
                "Carpintería con presupuestos a medida que se convierten en factura, stock de materiales, tareas "
                "agrupadas por proyecto y gastos"
            ),
        ),
        "food_workshop": (
            (
                "Obrador de producción alimentaria con recetas BOM, órdenes de producción, control de calidad, "
                "inventario materias primas, reparto B2B y trazabilidad de lotes"
            ),
            (
                "Obrador artesano con pedidos de venta de otros negocios, tarifas por grupo de clientes, venta por "
                "unidades o al peso, stock y facturación"
            ),
        ),
        "manufacturing": (
            (
                "Manufactura o fábrica con listas de materiales, órdenes de fabricación, MRP, control de calidad y "
                "seguimiento de costes"
            ),
            "",
        ),
        "barber_shop": (
            "Barbería con cola walk-in, servicios express",
            (
                "Barbería con agenda de citas por profesional, reservas online, comisiones del equipo y venta de "
                "productos"
            ),
        ),
        "beauty_center": (
            "Centro estética con agenda cabina, bonos sesiones, consentimientos",
            (
                "Centro de estética con agenda de citas por profesional, reservas online, bonos de sesiones y venta "
                "de productos"
            ),
        ),
        "gym": (
            "Gimnasio con membresías, cuotas, control acceso, reserva clases",
            (
                "Gimnasio con agenda de citas para los entrenamientos personales, bonos de sesiones, venta de "
                "productos y control horario del equipo"
            ),
        ),
        "hair_salon": (
            "Peluquería con agenda citas, ficha fórmulas, comisiones, venta productos",
            (
                "Peluquería con agenda de citas, reservas online, fichas de clientes con sus notas y sus visitas, "
                "comisiones del equipo y venta de productos"
            ),
        ),
        "massage_therapy": (
            (
                "Centro de masajes o terapias con agenda de citas, gestión de terapeutas, bonos de sesiones e "
                "historial del cliente"
            ),
            (
                "Centro de masajes con agenda de citas por terapeuta, reservas online, bonos de sesiones y fichas de "
                "clientes con sus visitas"
            ),
        ),
        "physiotherapy": (
            "Fisioterapia con ficha evolución, bonos sesiones, agenda",
            (
                "Clínica de fisioterapia con agenda de citas por fisioterapeuta, citas periódicas, reservas online y "
                "bonos de sesiones"
            ),
        ),
        "spa": (
            "Spa con circuitos, reserva online, paquetes combinados",
            "Spa con reservas online, agenda de citas por profesional, bonos de sesiones y venta de productos",
        ),
        "tattoo_studio": (
            "Tatuajes con portfolio, consentimientos, presupuestos diseño",
            (
                "Estudio de tatuajes con agenda de citas por artista, presupuestos de diseños, fichas de clientes y "
                "página web con galería de trabajos"
            ),
        ),
        "vet_clinic": (
            (
                "Clínica veterinaria con historial clínico, agenda de citas, inventario de medicamentos, historial de"
                " vacunas y facturación integrada"
            ),
            (
                "Clínica veterinaria con agenda de citas por profesional, reservas online, venta de productos con "
                "control de stock y facturación"
            ),
        ),
        "accounting_firm": (
            (
                "Asesoría fiscal y contable con calendario fiscal, gestión multi-cliente, portal cliente, gestión "
                "documental y cumplimiento normativo"
            ),
            (
                "Asesoría fiscal y contable con agenda de citas, fichas de clientes, tareas del equipo con fecha "
                "límite, presupuestos y facturas"
            ),
        ),
        "consulting": (
            "Consultoría con timesheet, facturación horas, contratos, pipeline CRM",
            (
                "Consultoría con presupuestos que se convierten en factura, tareas agrupadas por proyecto, fichas de "
                "clientes y gastos"
            ),
        ),
        "it_services": (
            (
                "Empresa de servicios IT con helpdesk, contratos SLA, gestión de proyectos, seguimiento licencias y "
                "facturación recurrente"
            ),
            (
                "Empresa de servicios informáticos con presupuestos y facturas, tareas agrupadas por proyecto, stock "
                "de equipos y fichas de clientes"
            ),
        ),
        "law_firm": (
            "Despacho abogados con expedientes, timesheet legal, plazos judiciales",
            (
                "Despacho de abogados con agenda de citas, tareas con fecha límite para el equipo, presupuestos que "
                "se convierten en factura y fichas de clientes"
            ),
        ),
        "marketing_agency": (
            (
                "Agencia de marketing o publicidad con gestión de proyectos creativos, briefings, control horario, "
                "freelancers e informes a clientes"
            ),
            (
                "Agencia de marketing o publicidad con tareas agrupadas por proyecto, presupuestos que se convierten "
                "en factura, control horario y gastos de proveedores"
            ),
        ),
        "property_management": (
            (
                "Administración de fincas con gestión de inquilinos, cobro de alquileres, seguimiento de incidencias,"
                " informe propietario y contratos"
            ),
            (
                "Administración de fincas con facturación, tareas con responsable y fecha límite, fichas de clientes "
                "y gastos"
            ),
        ),
        "real_estate_agency": (
            (
                "Agencia inmobiliaria con catálogo de propiedades, matching de clientes, agenda de visitas, gestión "
                "de contratos y comisiones"
            ),
            (
                "Agencia inmobiliaria con agenda de visitas por agente, fichas de clientes, tareas para el equipo y "
                "facturación"
            ),
        ),
        "vacation_rental_mgmt": (
            (
                "Empresa de gestión de apartamentos turísticos con multi-propiedad, channel manager, coordinación "
                "limpieza y liquidación propietarios"
            ),
            "",
        ),
        "butcher_shop": (
            "Carnicería con trazabilidad lotes, despiece, balanza, alérgenos",
            (
                "Carnicería con venta al peso, alérgenos de cada producto, encargos online para recoger y control de "
                "stock y de mermas"
            ),
        ),
        "electronics_retail": (
            (
                "Tienda de electrónica o informática con número de serie, garantías, servicio técnico, trade-in y "
                "financiación"
            ),
            (
                "Tienda de electrónica o informática con TPV, control de stock, etiquetas con código de barras, citas"
                " para el servicio técnico y presupuestos"
            ),
        ),
        "fashion_retail": (
            "Tienda de moda con variantes talla/color, temporadas/colecciones, rebajas masivas y fidelización",
            (
                "Tienda de ropa con TPV, descuentos al cobrar, devoluciones, control de stock y etiquetas con código "
                "de barras"
            ),
        ),
        "fruit_shop": (
            "Frutería con balanza, venta peso/unidad, precios variables, merma",
            "Frutería con venta por piezas o al peso, venta a precio libre y control de stock y de mermas",
        ),
        "pet_shop": (
            "Tienda mascotas con ficha mascota, suscripciones pienso, peluquería canina",
            (
                "Tienda de mascotas con TPV, venta al peso, control de stock y agenda de citas con reservas online "
                "para la peluquería canina"
            ),
        ),
        "pharmacy": (
            (
                "Farmacia o parafarmacia con trazabilidad lotes, control caducidad, ficha paciente, fidelización y "
                "cumplimiento normativo"
            ),
            (
                "Farmacia o parafarmacia con TPV, stock que baja con cada venta, panel con los productos que se están"
                " agotando y fichas de clientes"
            ),
        ),
        "supermarket": (
            (
                "Supermercado o tienda de alimentación con gran catálogo, lectura de códigos de barras, balanza, "
                "control de caducidad y fidelización"
            ),
            (
                "Supermercado o tienda de alimentación con TPV, productos importados desde Excel, venta al peso, "
                "etiquetas con código de barras y panel con los productos que se están agotando"
            ),
        ),
        "tobacco_shop": (
            "Estanco con precios regulados, comisión lotería, control stock tabaco",
            (
                "Estanco con TPV, productos por categorías, panel con los productos que se están agotando y arqueo de"
                " caja en cada turno"
            ),
        ),
    },
}


def _rewrite(apps, *, back: bool) -> None:
    BusinessType = apps.get_model("hubs", "BusinessType")
    now = timezone.now()
    for field, copies in DESCRIPTIONS.items():
        for code, (seeded, written) in copies.items():
            was, becomes = (written, seeded) if back else (seeded, written)
            BusinessType.objects.filter(code=code, **{field: was}).update(**{field: becomes, "updated_at": now})


def say_what_the_apps_do(apps, schema_editor):
    _rewrite(apps, back=False)


def say_what_they_said(apps, schema_editor):
    _rewrite(apps, back=True)


class Migration(migrations.Migration):

    dependencies = [
        ("hubs", "0045_business_status_words_of_the_panel"),
    ]

    operations = [
        migrations.RunPython(say_what_the_apps_do, say_what_they_said),
    ]
