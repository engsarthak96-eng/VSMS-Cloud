"""Local AI/ML chatbot for VSMS.

A small Multinomial Naive Bayes classifier is trained at application startup
using vehicle-service intents. No API key or internet connection is required.
"""
import math
import re
from collections import Counter, defaultdict

TRAINING_DATA = {
    "greeting": [
        "hello", "hi", "hey", "good morning", "good afternoon", "namaste",
        "hello chatbot", "can you help me"
    ],
    "book_service": [
        "how can i book a service", "book service", "make an appointment",
        "schedule service", "i want to book my vehicle", "service appointment",
        "how to schedule a service"
    ],
    "service_status": [
        "check service status", "where is my vehicle", "track my service",
        "service progress", "what is the status of my vehicle", "track vehicle",
        "is my service completed"
    ],
    "services": [
        "what services do you provide", "available services", "types of service",
        "what can you repair", "vehicle services", "tell me about services"
    ],
    "payment": [
        "how can i pay", "payment methods", "how to pay invoice", "upi payment",
        "can i pay by qr", "payment options", "how do i pay my bill"
    ],
    "invoice": [
        "where is my invoice", "show my bill", "invoice details", "how to get bill",
        "service bill", "billing information", "where can i see invoice"
    ],
    "vehicle": [
        "how to add vehicle", "add my car", "register vehicle", "vehicle details",
        "how can i add a bike", "manage my vehicles"
    ],
    "appointment": [
        "appointment details", "my appointment", "change appointment", "cancel appointment",
        "appointment date", "appointment information"
    ],
    "security": [
        "is my data safe", "security", "can another customer see my data",
        "can admin see other workshop data", "privacy", "is my account secure"
    ],
    "contact": [
        "contact service center", "support", "help desk", "customer support",
        "how can i contact the workshop"
    ],
    "thanks": [
        "thanks", "thank you", "thank you so much", "great thanks", "ok thanks"
    ],
}

RESPONSES = {
    "greeting": "Hello! 👋 I am the VSMS AI Service Assistant. I can help with bookings, service status, invoices, payments, vehicles and general workshop questions.",
    "book_service": "You can book a service from **Book Service**. Select your vehicle, choose the service, select a preferred date/time and submit the appointment request.",
    "service_status": "Open **Live Tracking** or **My Appointments** to see the current service status. Typical stages are Pending, Approved, Repair Started, Completed and Delivered.",
    "services": "VSMS supports services such as Battery Service, Oil Change & Filter, Brake Inspection, AC Service & Refill, Engine Diagnostics, Suspension Check, Tyre Rotation and Full Service.",
    "payment": "Open your invoice and choose **Pay**. VSMS supports UPI QR, UPI ID, Debit/Credit Card, Net Banking and Wallet payment flows.",
    "invoice": "Open **Invoices** from your dashboard to view your service bills. After payment, the invoice status is updated to Paid.",
    "vehicle": "Open **My Vehicles** and use the add-vehicle option. Enter the registration number, make, model and other vehicle details, then save.",
    "appointment": "Your appointments are available under **My Appointments**. You can review the service, date, status and related vehicle information there.",
    "security": "VSMS uses login authentication, role-based access and backend ownership checks. Customers can access only their own records, while workshop data is isolated by service-center ownership in the supported architecture.",
    "contact": "For workshop-specific support, use the contact details shown in your VSMS profile/workshop pages or ask the workshop administrator.",
    "thanks": "You're welcome! 😊 I'm here whenever you need help with VSMS.",
}


def _tokenize(text):
    return re.findall(r"[a-z0-9]+", (text or "").lower())


class NaiveBayesChatbot:
    def __init__(self, data=None):
        self.data = data or TRAINING_DATA
        self.vocab = set()
        self.class_counts = Counter()
        self.word_counts = defaultdict(Counter)
        self.total_words = Counter()
        self._train()

    def _train(self):
        for label, examples in self.data.items():
            self.class_counts[label] += len(examples)
            for text in examples:
                tokens = _tokenize(text)
                self.vocab.update(tokens)
                self.word_counts[label].update(tokens)
                self.total_words[label] += len(tokens)

    def predict(self, text):
        tokens = _tokenize(text)
        if not tokens:
            return "greeting", RESPONSES["greeting"], 0.0

        total_examples = sum(self.class_counts.values())
        scores = {}
        vocab_size = max(len(self.vocab), 1)
        for label in self.class_counts:
            log_prob = math.log(self.class_counts[label] / total_examples)
            denominator = self.total_words[label] + vocab_size
            for token in tokens:
                log_prob += math.log((self.word_counts[label][token] + 1) / denominator)
            scores[label] = log_prob

        best = max(scores, key=scores.get)
        # Convert relative log scores into a simple confidence-like value.
        best_score = scores[best]
        exp_scores = {k: math.exp(v - best_score) for k, v in scores.items()}
        confidence = exp_scores[best] / sum(exp_scores.values())

        if confidence < 0.30:
            answer = (
                "I’m not fully sure what you mean. 🤔 Try asking about **service booking, "
                "service status, invoices, payments, vehicles, appointments or available services**."
            )
            return "fallback", answer, confidence
        return best, RESPONSES[best], confidence


chatbot = NaiveBayesChatbot()
