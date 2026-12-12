"""Default customer support & FAQ knowledge base entries."""

from __future__ import annotations

SEED_FAQS: list[dict] = [
    {
        "category": "Orders & Tracking",
        "intent": "order_tracking",
        "question": "How do I track my order status?",
        "answer": (
            "You can track your order anytime from the 'My Orders' page using your Order ID "
            "(for example, #ORD-12345) and email address. Once shipped, a live carrier tracking "
            "link is also sent to your inbox."
        ),
        "patterns": [
            "where is my order",
            "track package",
            "check order status",
            "shipment tracking link",
            "has my order shipped yet",
        ],
        "followups": [
            "How long does shipping take?",
            "Can I change my shipping address?",
            "What if my package is delayed?",
        ],
    },
    {
        "category": "Orders & Tracking",
        "intent": "order_cancellation",
        "question": "Can I cancel or modify my order after placing it?",
        "answer": (
            "Orders can be canceled or modified within 60 minutes of checkout while they are still "
            "in 'Processing' status. Open 'My Orders', select the order, and click 'Cancel or Edit'. "
            "If it has already shipped, you can initiate a free return once it arrives."
        ),
        "patterns": [
            "cancel my order",
            "stop shipment",
            "change items in order",
            "edit order after checkout",
            "modify order",
        ],
        "followups": [
            "How do refunds work?",
            "How do I start a return?",
            "How do I track my order status?",
        ],
    },
    {
        "category": "Orders & Tracking",
        "intent": "change_shipping_address",
        "question": "How do I update my shipping address?",
        "answer": (
            "If your order has not been dispatched yet, go to 'My Orders' -> 'Edit Shipping Address' "
            "to update it immediately. If the carrier already has the parcel, please share your Order ID "
            "so our support team can request a carrier intercept."
        ),
        "patterns": [
            "wrong delivery address",
            "change delivery location",
            "update shipping address",
            "shipped to wrong address",
        ],
        "followups": [
            "Can I cancel or modify my order?",
            "Talk to a support agent",
        ],
    },
    {
        "category": "Shipping & Delivery",
        "intent": "shipping_times",
        "question": "How long does standard and express shipping take?",
        "answer": (
            "Standard domestic shipping takes 3–5 business days (free on orders over $50). "
            "Express shipping delivers in 1–2 business days for a flat $12 fee. "
            "Orders placed before 2:00 PM local time ship the same business day."
        ),
        "patterns": [
            "delivery time",
            "how fast is shipping",
            "express delivery cost",
            "when will my package arrive",
            "shipping options and rates",
        ],
        "followups": [
            "Do you offer international shipping?",
            "How do I track my order status?",
        ],
    },
    {
        "category": "Shipping & Delivery",
        "intent": "international_shipping",
        "question": "Do you ship internationally and how much does it cost?",
        "answer": (
            "Yes! We ship to over 45 countries across North America, Europe, and Asia-Pacific. "
            "International delivery takes 6–12 business days, and duties/taxes are calculated "
            "transparently at checkout so there are no surprise fees on delivery."
        ),
        "patterns": [
            "ship outside the country",
            "worldwide delivery",
            "customs and import duties",
            "international shipping rates",
            "deliver to europe or canada",
        ],
        "followups": [
            "How long does standard shipping take?",
            "What is your return policy?",
        ],
    },
    {
        "category": "Shipping & Delivery",
        "intent": "delayed_or_lost_package",
        "question": "What should I do if my package is delayed or marked delivered but missing?",
        "answer": (
            "If tracking shows no movement for more than 48 hours or marks 'Delivered' without arrival, "
            "check nearby entrances/mailrooms first and wait 24 hours for carrier scan corrections. "
            "If it still hasn't appeared, share your Order ID and we will send a free replacement or full refund."
        ),
        "patterns": [
            "package lost in transit",
            "marked delivered but not received",
            "order stuck in transit",
            "missing delivery",
            "shipment delayed",
        ],
        "followups": [
            "Talk to a support agent",
            "How do refunds work?",
        ],
    },
    {
        "category": "Returns & Refunds",
        "intent": "return_policy",
        "question": "What is your return and exchange policy?",
        "answer": (
            "We offer a 30-day hassle-free return and exchange window from the delivery date. "
            "Items should be unused and in original packaging. Prepaid return shipping labels "
            "are provided free of charge for all domestic orders."
        ),
        "patterns": [
            "how do I return an item",
            "return window",
            "exchange product size",
            "send back damaged item",
            "start a return",
        ],
        "followups": [
            "How long do refunds take?",
            "Are return shipping labels free?",
        ],
    },
    {
        "category": "Returns & Refunds",
        "intent": "refund_timeline",
        "question": "How long does it take to receive my refund?",
        "answer": (
            "Refunds are issued to your original payment method within 24 hours after your return "
            "is scanned by the carrier. Depending on your bank or card issuer, funds typically "
            "appear on your statement in 3–5 business days."
        ),
        "patterns": [
            "when will I get my money back",
            "refund status",
            "refund processing time",
            "haven't received my refund",
        ],
        "followups": [
            "What payment methods do you accept?",
            "Talk to a support agent",
        ],
    },
    {
        "category": "Billing & Payments",
        "intent": "payment_methods",
        "question": "What payment methods and currencies do you accept?",
        "answer": (
            "We accept Visa, Mastercard, American Express, PayPal, Apple Pay, Google Pay, and "
            "Shop Pay. All transactions are encrypted with TLS 1.3 and processed via PCI-DSS "
            "Level 1 compliant gateways."
        ),
        "patterns": [
            "can I pay with paypal",
            "credit cards accepted",
            "apple pay support",
            "payment options",
            "failed card payment",
        ],
        "followups": [
            "How do I download an invoice or receipt?",
            "How do promo codes work?",
        ],
    },
    {
        "category": "Billing & Payments",
        "intent": "invoice_and_tax",
        "question": "How can I download my invoice or VAT receipt?",
        "answer": (
            "You can download PDF invoices from 'My Orders' -> select your order -> 'Download Invoice'. "
            "To add a company name or Tax/VAT ID to your billing profile, update 'Billing Details' "
            "under Account Settings before downloading."
        ),
        "patterns": [
            "get my receipt",
            "billing invoice pdf",
            "add VAT number to invoice",
            "tax receipt for expense report",
        ],
        "followups": [
            "How do I update my billing card?",
            "What payment methods do you accept?",
        ],
    },
    {
        "category": "Billing & Payments",
        "intent": "promo_codes",
        "question": "How do I apply a discount or promo code?",
        "answer": (
            "Enter your promo code in the 'Discount Code' box at checkout and click 'Apply' before "
            "completing payment. Only one promotional code can be applied per order, and gift cards "
            "can be combined with active promo codes."
        ),
        "patterns": [
            "coupon code not working",
            "apply discount code",
            "promo code expired",
            "student discount",
        ],
        "followups": [
            "Can I cancel or modify my order?",
            "What payment methods do you accept?",
        ],
    },
    {
        "category": "Account & Security",
        "intent": "password_reset",
        "question": "How do I reset my password or unlock my account?",
        "answer": (
            "Click 'Forgot Password' on the sign-in screen and enter your registered email address. "
            "You will receive a secure reset link valid for 15 minutes. If you do not see it, "
            "check your spam folder or verify you used the same email as checkout."
        ),
        "patterns": [
            "forgot my password",
            "cant log in",
            "account locked",
            "reset login credentials",
            "didn't get reset email",
        ],
        "followups": [
            "How do I enable two-factor authentication?",
            "How do I delete my account?",
        ],
    },
    {
        "category": "Account & Security",
        "intent": "two_factor_auth",
        "question": "How do I enable or recover two-factor authentication (2FA)?",
        "answer": (
            "Go to Account Settings -> Security -> 'Two-Factor Authentication' to link an "
            "authenticator app or SMS backup. Save your 10 one-time recovery codes in a safe place; "
            "if you lose your device, use a recovery code or contact support for identity verification."
        ),
        "patterns": [
            "setup 2fa",
            "lost authenticator app",
            "mfa backup codes",
            "two step verification",
        ],
        "followups": [
            "How do I reset my password?",
            "Talk to a support agent",
        ],
    },
    {
        "category": "Subscriptions & Plans",
        "intent": "subscription_manage",
        "question": "How do I upgrade, pause, or cancel my subscription?",
        "answer": (
            "You can upgrade, downgrade, pause, or cancel anytime under Account -> 'Subscriptions'. "
            "Upgrades take effect immediately with prorated billing, while cancellations keep your "
            "benefits active until the end of the current billing cycle with no cancellation fees."
        ),
        "patterns": [
            "cancel my subscription",
            "pause monthly plan",
            "upgrade to pro plan",
            "stop recurring billing",
            "change subscription tier",
        ],
        "followups": [
            "How do refunds work?",
            "How can I download my invoice?",
        ],
    },
    {
        "category": "Technical Support",
        "intent": "technical_troubleshooting",
        "question": "The app or website is showing an error or won't load. What should I try?",
        "answer": (
            "First, refresh the page, clear your browser cache/cookies, or try an incognito window. "
            "On the mobile app, verify you are running the latest version and check your network "
            "connection. If the error persists, share the error code or screenshot details and we'll investigate."
        ),
        "patterns": [
            "website not loading",
            "app keeps crashing",
            "getting 500 error",
            "checkout button broken",
            "bug report technical issue",
        ],
        "followups": [
            "Talk to a support agent",
            "How do I reset my password?",
        ],
    },
    {
        "category": "Warranty & Contact",
        "intent": "warranty_coverage",
        "question": "What does your product warranty cover?",
        "answer": (
            "All hardware and flagship products include a 12-month manufacturer warranty covering "
            "defects in materials and workmanship. Accidental damage and normal wear are excluded. "
            "Claims can be submitted with your Order ID and a brief photo of the defect."
        ),
        "patterns": [
            "product stopped working",
            "warranty claim",
            "damaged on arrival",
            "repair or replacement warranty",
        ],
        "followups": [
            "What is your return policy?",
            "Talk to a support agent",
        ],
    },
    {
        "category": "Warranty & Contact",
        "intent": "contact_hours",
        "question": "What are your customer support hours and contact channels?",
        "answer": (
            "Our AI assistant is available 24/7. Live human specialists are available Monday–Saturday, "
            "8:00 AM – 8:00 PM EST via live chat, email (support@novasupport.example), and phone. "
            "You can also say 'talk to a human' anytime to open a priority ticket."
        ),
        "patterns": [
            "support phone number",
            "email customer service",
            "business hours",
            "speak to customer care",
        ],
        "followups": [
            "Talk to a support agent",
            "How do I track my order status?",
        ],
    },
]
