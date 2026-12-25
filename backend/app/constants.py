"""Shared domain constants: categories, Indian bank column aliases, and merchant keywords."""

from __future__ import annotations

from typing import Dict, List

DEFAULT_CATEGORIES: List[Dict[str, str]] = [
    {"name": "Food & Dining", "color": "#16a34a", "icon": "utensils", "description": "Restaurants, cafes, food delivery, groceries"},
    {"name": "Shopping", "color": "#0d9488", "icon": "shopping-bag", "description": "Retail, apparel, electronics, e-commerce"},
    {"name": "Transportation", "color": "#0284c7", "icon": "car", "description": "Fuel, cab rides, metro, tolls, vehicle care"},
    {"name": "Entertainment", "color": "#7c3aed", "icon": "film", "description": "Movies, gaming, concerts, events"},
    {"name": "Education", "color": "#2563eb", "icon": "graduation-cap", "description": "Tuition, books, courses, certifications"},
    {"name": "Healthcare", "color": "#dc2626", "icon": "heart-pulse", "description": "Hospitals, pharmacy, lab tests, insurance"},
    {"name": "Travel", "color": "#ea580c", "icon": "plane", "description": "Flights, hotels, rail tickets, holidays"},
    {"name": "Utilities", "color": "#ca8a04", "icon": "zap", "description": "Electricity, water, gas, broadband, mobile bills"},
    {"name": "Rent", "color": "#4f46e5", "icon": "home", "description": "House rent, maintenance, security deposit"},
    {"name": "Investments", "color": "#059669", "icon": "trending-up", "description": "Mutual funds, SIPs, stocks, FD, PPF, NPS"},
    {"name": "Transfers", "color": "#64748b", "icon": "arrow-left-right", "description": "Self transfers, UPI/NEFT/IMPS person transfers"},
    {"name": "Subscriptions", "color": "#9333ea", "icon": "repeat", "description": "Streaming, SaaS, memberships, cloud plans"},
    {"name": "Personal Care", "color": "#db2777", "icon": "sparkles", "description": "Salon, gym, wellness, cosmetics"},
    {"name": "Other", "color": "#94a3b8", "icon": "circle-dot", "description": "Uncategorized or miscellaneous items"},
]

CATEGORY_NAMES = [c["name"] for c in DEFAULT_CATEGORIES]
CATEGORY_COLOR_MAP: Dict[str, str] = {c["name"]: c["color"] for c in DEFAULT_CATEGORIES}

INCOME_KEYWORDS: List[str] = [
    "salary", "payroll", "stipend", "bonus", "dividend", "interest credit",
    "int.pd", "cashback", "refund", "reimbursement", "freelance", "consulting fee",
    "razorpay payout", "neft cr", "imps cr", "ach cr",
]

# Merchant & description keyword dictionary for rule-based categorization.
# Ordered so specific categories (Subscriptions, Investments, Rent, Utilities)
# are evaluated before broad ones (Shopping, Transfers).
CATEGORY_KEYWORDS: Dict[str, List[str]] = {
    "Subscriptions": [
        "netflix", "spotify", "amazon prime", "prime video", "hotstar", "disney+",
        "disney plus", "jiocinema", "sonyliv", "zee5", "youtube premium",
        "apple.com/bill", "icloud", "google one", "google storage", "microsoft 365",
        "office 365", "adobe", "notion", "figma", "canva", "chatgpt", "openai",
        "claude", "github", "dropbox", "slack", "zoom", "audible", "kindle unlimited",
        "linkedin premium", "swiggy one", "zomato gold", "cult.fit", "cultfit",
        "membership", "subscription", "recurring", "renewal", "auto-debit",
    ],
    "Investments": [
        "zerodha", "groww", "upstox", "angel one", "angelone", "kuvera", "coin by zerodha",
        "sip", "mutual fund", "iccl", "bse star", "cams", "kfintech", "nsdl", "cdsl",
        "ppf", "nps", "epf", "smallcase", "etmoney", "indmoney", "paytm money",
        "fixed deposit", "recurring deposit", "sovereign gold", "sgb", "lic ",
        "hdfc life", "sbi life", "icici pru", "max life", "kotak life", "amfi",
    ],
    "Rent": [
        "house rent", "rent payment", "nobroker", "cred rent", "mygate",
        "apartment maintenance", "society maintenance", "landlord", "lease",
        "rent", "brokerage", "security deposit", "magicbricks", "housing.com",
    ],
    "Utilities": [
        "electricity", "bescom", "tata power", "adani electricity", "mseb", "mahavitaran",
        "tpddl", "bses", "uppcl", "tneb", "cesc", "bwssb", "water bill", "jal board",
        "piped gas", "igl", "mgl", "adani gas", "indane", "hp gas", "bharat gas",
        "airtel", "jio fiber", "jiofiber", "jio ", "vi postpaid", "vodafone", "bsnl",
        "act fibernet", "hathway", "broadband", "wifi", "internet bill", "mobile recharge",
        "postpaid", "prepaid", "dth", "tata play", "tatasky", "dish tv", "bbps",
        "billdesk", "utility", "gas agency",
    ],
    "Food & Dining": [
        "swiggy", "zomato", "blinkit", "zepto", "instamart", "bigbasket", "bbdaily",
        "dmart", "reliance fresh", "reliance smart", "more supermarket", "spencer",
        "nature's basket", "starbucks", "cafe coffee day", "ccd", "blue tokai",
        "third wave", "mcdonald", "kfc", "domino", "pizza hut", "burger king",
        "subway", "haldiram", "barbeque nation", "behrouz", "eatclub", "freshmenu",
        "restaurant", "cafe", "bakery", "bistro", "dining", "eatery", "sweet",
        "supermarket", "grocery", "groceries", "kirana", "fresh produce", "dairy",
    ],
    "Transportation": [
        "uber", "ola", "rapido", "namma yatri", "blu smart", "blusmart", "meru",
        "metro", "dmrc", "bmrc", "fastag", "toll", "parking", "petrol", "diesel",
        "indian oil", "iocl", "bharat petroleum", "bpcl", "hpcl", "hindustan petroleum",
        "shell ", "fuel", "auto rickshaw", "cab", "taxi", "service center", "tyre",
        "bounce", "yulu", "zoomcar",
    ],
    "Travel": [
        "indigo", "air india", "vistara", "akasa", "spicejet", "goair", "airasia",
        "irctc", "redbus", "abhibus", "makemytrip", "mmt", "goibibo", "cleartrip",
        "yatra", "easemytrip", "booking.com", "airbnb", "oyo", "treebo", "fabhotel",
        "marriott", "taj hotel", "itc hotel", "lemon tree", "hyatt", "resort",
        "airline", "flight", "hotel", "train ticket", "railway", "visa fee", "forex",
    ],
    "Healthcare": [
        "apollo", "pharmeasy", "1mg", "tata 1mg", "netmeds", "medplus", "practo",
        "max hospital", "fortis", "manipal hospital", "narayana health", "medanta",
        "aiims", "clinic", "hospital", "doctor", "dental", "dentist", "pharmacy",
        "chemist", "medical", "diagnostic", "dr lal", "thyrocare", "metropolis",
        "health check", "lab test", "medicine", "optical", "lenskart", "star health",
        "hdfc ergo", "niva bupa", "care health",
    ],
    "Education": [
        "coursera", "udemy", "edx", "pluralsight", "skillshare", "unacademy",
        "byju", "physics wallah", "vedantu", "upgrad", "simplilearn", "scaler",
        "tuition", "school fee", "college fee", "university", "exam fee", "iit",
        "nmims", "amity", "manipal", "bits", "book store", "books", "crossword",
        "stationery", "coaching", "workshop", "certification",
    ],
    "Entertainment": [
        "bookmyshow", "pvr", "inox", "cinepolis", "miraj cinemas", "district",
        "steam", "playstation", "psn", "xbox", "nintendo", "epic games", "riot",
        "insider.in", "paytm insider", "concert", "theatre", "museum", "theme park",
        "wonderla", "imagica", "bowling", "gaming", "cinema", "movie",
    ],
    "Personal Care": [
        "nykaa", "purplle", "sephora", "urban company", "urbanclap", "salon",
        "looks salon", "lakme", "enrich", "barber", "spa", "massage", "gym",
        "gold's gym", "anytime fitness", "fitness", "wellness", "yoga", "pilates",
        "skincare", "cosmetics", "grooming",
    ],
    "Shopping": [
        "amazon", "flipkart", "myntra", "ajio", "meesho", "tatacliq", "tata cliq",
        "snapdeal", "croma", "reliance digital", "vijay sales", "apple store",
        "unicorn", "decathlon", "ikea", "pepperfry", "urban ladder", "firstcry",
        "zara", "h&m", "uniqlo", "westside", "lifestyle", "shoppers stop", "pantaloons",
        "max fashion", "nike", "adidas", "puma", "levis", "retail", "mall", "store",
    ],
    "Transfers": [
        "neft", "rtgs", "imps", "upi/", "upi-", "self transfer", "fund transfer",
        "atm wdl", "atm withdrawal", "cash withdrawal", "sent to", "transfer to",
        "paytm wallet", "mobikwik", "phonepe", "google pay", "gpay",
    ],
}

# Column alias matching for Indian & international bank CSV exports (HDFC, ICICI, SBI, Axis, Kotak, etc.)
CSV_COLUMN_ALIASES: Dict[str, List[str]] = {
    "date": [
        "date", "txn date", "txndate", "transaction date", "value dt", "value date",
        "tran date", "posting date", "trans date", "txn. date", "dt", "entry date",
    ],
    "description": [
        "narration", "description", "particulars", "transaction remarks",
        "remarks", "transaction description", "details", "txn details",
        "transaction particulars", "memo", "merchant", "narrative", "name",
    ],
    "debit": [
        "withdrawal amt.", "withdrawal amt", "withdrawal amount", "withdrawal amount (inr)",
        "debit", "debit amount", "dr", "dr amount", "dr.", "withdrawals", "money out",
        "paid out", "expense", "debit (inr)", "withdrawal (inr)",
    ],
    "credit": [
        "deposit amt.", "deposit amt", "deposit amount", "deposit amount (inr)",
        "credit", "credit amount", "cr", "cr amount", "cr.", "deposits", "money in",
        "paid in", "income", "credit (inr)", "deposit (inr)",
    ],
    "amount": [
        "amount", "transaction amount", "txn amount", "amt", "amount (inr)",
        "net amount", "value", "total", "inr amount",
    ],
    "type": [
        "type", "dr/cr", "cr/dr", "dr / cr", "cr / dr", "transaction type",
        "txn type", "direction", "debit/credit", "indicator",
    ],
    "balance": [
        "closing balance", "balance", "running balance", "bal", "available balance",
        "balance (inr)", "closing bal", "ledger balance",
    ],
    "reference": [
        "chq./ref.no.", "chq./ref.no", "ref no", "ref no.", "ref no./cheque no.",
        "chq / ref no", "chq/ref no", "reference", "reference number", "reference no",
        "utr", "utr number", "cheque no", "cheque number", "chq no", "chqno",
        "tran id", "transaction id", "txn id", "ref/cheque no", "chq/ref number",
    ],
}

SUPPORTED_CURRENCIES = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}
