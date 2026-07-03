"""All ORM mappers. Importing this package registers every table on Base.metadata."""

from app.models.tenancy import Tenant, User
from app.models.expenses import Budget, ImportBatch, Transaction
from app.models.invoicing import Client, Invoice, InvoiceItem, InvoicePayment
from app.models.lending import Loan
from app.models.investing import AssetPrice, Holding, Portfolio
from app.models.goals import GoalContribution, SavingsGoal
from app.models.platform import AuditLog, HealthScore, Insight, Notification

__all__ = [
    "Tenant",
    "User",
    "Budget",
    "ImportBatch",
    "Transaction",
    "Client",
    "Invoice",
    "InvoiceItem",
    "InvoicePayment",
    "Loan",
    "AssetPrice",
    "Holding",
    "Portfolio",
    "GoalContribution",
    "SavingsGoal",
    "AuditLog",
    "HealthScore",
    "Insight",
    "Notification",
]
