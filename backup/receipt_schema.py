
# ==========================================
# EXPENDUR - RECEIPT DATA SCHEMA
# Phase 8.8
# ==========================================


# 1. Import required libraries

from typing import Optional, Literal

from pydantic import BaseModel, Field


# ==========================================
# 2. Supporting evidence
# ==========================================

class ReceiptEvidence(BaseModel):

    page_number: int = Field(
        description="Page containing the evidence"
    )

    source_text: str = Field(
        description="Original visible supporting text"
    )


# ==========================================
# 3. Individual extracted field
# ==========================================

class ExtractedField(BaseModel):

    label: str

    value: Optional[str] = None

    normalized_value: Optional[str] = None

    unit: Optional[str] = None

    certainty: Literal[
        "clear",
        "uncertain",
        "unreadable",
        "missing"
    ]

    evidence: list[ReceiptEvidence] = Field(
        default_factory=list
    )

    notes: Optional[str] = None


# ==========================================
# 4. Document classification
# ==========================================

class DocumentInformation(BaseModel):

    document_type: str

    document_title: Optional[str] = None

    languages: list[str] = Field(
        default_factory=list
    )

    description: Optional[str] = None


# ==========================================
# 5. Merchant information
# ==========================================

class MerchantInformation(BaseModel):

    name: Optional[ExtractedField] = None

    address: Optional[ExtractedField] = None

    tax_registration: Optional[
        ExtractedField
    ] = None

    branch: Optional[ExtractedField] = None

    additional_fields: list[
        ExtractedField
    ] = Field(default_factory=list)


# ==========================================
# 6. Transaction information
# ==========================================

class TransactionInformation(BaseModel):

    invoice_number: Optional[
        ExtractedField
    ] = None

    receipt_number: Optional[
        ExtractedField
    ] = None

    transaction_date: Optional[
        ExtractedField
    ] = None

    transaction_time: Optional[
        ExtractedField
    ] = None

    payment_method: Optional[
        ExtractedField
    ] = None

    transaction_reference: Optional[
        ExtractedField
    ] = None

    currency: Optional[
        ExtractedField
    ] = None

    additional_fields: list[
        ExtractedField
    ] = Field(default_factory=list)


# ==========================================
# 7. Financial amount
# ==========================================

class FinancialAmount(BaseModel):

    label: str

    original_value: Optional[str] = None

    amount: Optional[str] = None

    currency: Optional[str] = None

    certainty: Literal[
        "clear",
        "uncertain",
        "unreadable",
        "missing"
    ]

    evidence: list[
        ReceiptEvidence
    ] = Field(default_factory=list)

    notes: Optional[str] = None


# ==========================================
# 8. Tax components
# ==========================================

class TaxComponent(BaseModel):

    tax_name: str

    rate_percent: Optional[str] = None

    taxable_amount: Optional[str] = None

    tax_amount: Optional[str] = None

    currency: Optional[str] = None

    included_in_total: Optional[bool] = None

    evidence: list[
        ReceiptEvidence
    ] = Field(default_factory=list)


# ==========================================
# 9. Financial information
# ==========================================

class FinancialInformation(BaseModel):

    subtotal: Optional[
        FinancialAmount
    ] = None

    discount: Optional[
        FinancialAmount
    ] = None

    total_tax: Optional[
        FinancialAmount
    ] = None

    grand_total: Optional[
        FinancialAmount
    ] = None

    amount_paid: Optional[
        FinancialAmount
    ] = None

    balance_due: Optional[
        FinancialAmount
    ] = None

    taxes: list[
        TaxComponent
    ] = Field(default_factory=list)

    additional_charges: list[
        FinancialAmount
    ] = Field(default_factory=list)

    reference_amounts: list[
        FinancialAmount
    ] = Field(default_factory=list)


# ==========================================
# 10. Individual line item
# ==========================================

class ReceiptLineItem(BaseModel):

    description: str

    quantity: Optional[str] = None

    unit: Optional[str] = None

    unit_price: Optional[str] = None

    tax_rate_percent: Optional[str] = None

    amount: Optional[str] = None

    currency: Optional[str] = None

    page_number: int

    evidence: list[
        ReceiptEvidence
    ] = Field(default_factory=list)

    additional_fields: list[
        ExtractedField
    ] = Field(default_factory=list)


# ==========================================
# 11. Page-level transcription
# ==========================================

class ReceiptPage(BaseModel):

    page_number: int

    raw_text: str

    unreadable_sections: list[str] = Field(
        default_factory=list
    )


# ==========================================
# 12. AI observations
# ==========================================

class ReceiptObservation(BaseModel):

    category: Literal[
        "financial",
        "document_quality",
        "missing_information",
        "inconsistency",
        "general"
    ]

    description: str

    evidence: list[
        ReceiptEvidence
    ] = Field(default_factory=list)

    requires_review: bool


# ==========================================
# 13. Complete structured receipt
# ==========================================

class StructuredReceipt(BaseModel):

    document: DocumentInformation

    merchant: MerchantInformation

    transaction: TransactionInformation

    financial: FinancialInformation

    line_items: list[
        ReceiptLineItem
    ] = Field(default_factory=list)

    dynamic_fields: list[
        ExtractedField
    ] = Field(default_factory=list)

    pages: list[
        ReceiptPage
    ] = Field(default_factory=list)

    observations: list[
        ReceiptObservation
    ] = Field(default_factory=list)

    missing_fields: list[str] = Field(
        default_factory=list
    )

    uncertainties: list[str] = Field(
        default_factory=list
    )

    summary: str
