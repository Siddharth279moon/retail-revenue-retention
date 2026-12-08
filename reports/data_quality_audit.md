# Source data quality audit

Observed facts from the verified UCI workbook. Counts include source rows without cleaning. Monetary sums are provisional inspection totals of parseable quantity × price, not cleaned revenue. Dates have no confirmed timezone.

## Year 2009-2010

- Rows: 525,461; original columns: Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country.
- Invoice timestamps: 2009-12-01 07:45:00 through 2010-12-09 20:01:00; unparseable: 0.
- Missing customer IDs: 107,927; C-prefixed invoice rows: 10,206.
- Exact duplicates within sheet: 6,418 groups and 6,865 excess rows.
- Invoice identifiers with multiple identified customers: 0.
- Stock codes outside five digits: 80,112; codes without digits: 2,782; descriptions matching possible non-merchandise terms: 2,865; blank descriptions: 2,928.
- C-prefixed rows with negative quantity: 10,205; negative-quantity rows without C prefix: 2,121.
- Provisional signed line amount: 9539484.634 GBP if the source price unit applies; rows without parseable quantity and price: 0.

### Source column types and missing values

| Original column | Python value types | Missing |
|---|---|---:|
| Invoice | {'int': 515252, 'str': 10209} | 0 |
| StockCode | {'int': 445349, 'str': 80112} | 0 |
| Description | {'str': 522530, 'NoneType': 2928, 'int': 3} | 2,928 |
| Quantity | {'int': 525461} | 0 |
| InvoiceDate | {'datetime': 525461} | 0 |
| Price | {'float': 519941, 'int': 5520} | 0 |
| Customer ID | {'int': 417534, 'NoneType': 107927} | 107,927 |
| Country | {'str': 525461} | 0 |

### Quantity and price signs

| Field | Positive | Zero | Negative | Missing | Unparseable |
|---|---:|---:|---:|---:|---:|
| quantity | 513,135 | 0 | 12,326 | 0 | 0 |
| price | 521,771 | 3,687 | 3 | 0 | 0 |

### Monthly source rows

| Month | Rows | Note |
|---|---:|---|
| 2009-12 | 45,228 |  |
| 2010-01 | 31,555 |  |
| 2010-02 | 29,388 |  |
| 2010-03 | 41,511 |  |
| 2010-04 | 34,057 |  |
| 2010-05 | 35,323 |  |
| 2010-06 | 39,983 |  |
| 2010-07 | 33,383 |  |
| 2010-08 | 33,306 |  |
| 2010-09 | 42,091 |  |
| 2010-10 | 59,098 |  |
| 2010-11 | 78,015 |  |
| 2010-12 | 22,523 | Partial calendar coverage by observed dates |

### Compact examples

Unusual stock codes, codes without digits, and descriptions suggesting non-merchandise entries (samples; not classifications):

```json
{
  "unusual_stock_codes": [
    {
      "code": "79323P",
      "description": "PINK CHERRY LIGHTS"
    },
    {
      "code": "79323W",
      "description": " WHITE CHERRY LIGHTS"
    },
    {
      "code": "48173C",
      "description": "DOOR MAT BLACK FLOCK "
    },
    {
      "code": "35004B",
      "description": "SET OF 3 BLACK FLYING DUCKS"
    },
    {
      "code": "84596F",
      "description": "SMALL MARSHMALLOWS PINK BOWL"
    },
    {
      "code": "84596L",
      "description": "BISCUITS SMALL BOWL LIGHT BLUE"
    },
    {
      "code": "84507B",
      "description": "STRIPES DESIGN MONKEY DOLL"
    },
    {
      "code": "84970S",
      "description": "HANGING HEART ZINC T-LIGHT HOLDER"
    },
    {
      "code": "84031A",
      "description": "CHARLIE+LOLA RED HOT WATER BOTTLE "
    },
    {
      "code": "84031B",
      "description": "CHARLIE LOLA BLUE HOT WATER BOTTLE "
    },
    {
      "code": "84032A",
      "description": "CHARLIE+LOLA PINK HOT WATER BOTTLE"
    },
    {
      "code": "84032B",
      "description": "CHARLIE + LOLA RED HOT WATER BOTTLE"
    }
  ],
  "special_codes": [
    {
      "code": "POST",
      "description": "POSTAGE"
    },
    {
      "code": "D",
      "description": "Discount"
    },
    {
      "code": "DOT",
      "description": "DOTCOM POSTAGE"
    },
    {
      "code": "M",
      "description": "Manual"
    },
    {
      "code": "BANK CHARGES",
      "description": " Bank Charges"
    },
    {
      "code": "PADS",
      "description": "PADS TO MATCH ALL CUSHIONS"
    },
    {
      "code": "ADJUST",
      "description": "Adjustment by john on 26/01/2010 16"
    },
    {
      "code": "ADJUST",
      "description": "Adjustment by john on 26/01/2010 17"
    },
    {
      "code": "DCGSSGIRL",
      "description": null
    },
    {
      "code": "GIFT",
      "description": null
    },
    {
      "code": "DCGSLBOY",
      "description": null
    },
    {
      "code": "m",
      "description": "Manual"
    }
  ],
  "possible_non_merchandise": [
    {
      "code": "POST",
      "description": "POSTAGE"
    },
    {
      "code": "D",
      "description": "Discount"
    },
    {
      "code": "DOT",
      "description": "DOTCOM POSTAGE"
    },
    {
      "code": "M",
      "description": "Manual"
    },
    {
      "code": "21347",
      "description": "GOTHIC CARRIAGE LANTERN"
    },
    {
      "code": "85168B",
      "description": "BLACK BAROQUE CARRIAGE CLOCK"
    },
    {
      "code": "85168A",
      "description": "WHITE BAROQUE CARRIAGE CLOCK"
    },
    {
      "code": "C2",
      "description": "CARRIAGE"
    }
  ]
}
```

## Year 2010-2011

- Rows: 541,910; original columns: Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country.
- Invoice timestamps: 2010-12-01 08:26:00 through 2011-12-09 12:50:00; unparseable: 0.
- Missing customer IDs: 135,080; C-prefixed invoice rows: 9,288.
- Exact duplicates within sheet: 4,879 groups and 5,268 excess rows.
- Invoice identifiers with multiple identified customers: 0.
- Stock codes outside five digits: 54,874; codes without digits: 2,797; descriptions matching possible non-merchandise terms: 3,003; blank descriptions: 1,454.
- C-prefixed rows with negative quantity: 9,288; negative-quantity rows without C prefix: 1,336.
- Provisional signed line amount: 9747765.934 GBP if the source price unit applies; rows without parseable quantity and price: 0.

### Source column types and missing values

| Original column | Python value types | Missing |
|---|---|---:|
| Invoice | {'int': 532619, 'str': 9291} | 0 |
| StockCode | {'str': 54874, 'int': 487036} | 0 |
| Description | {'str': 540455, 'NoneType': 1454, 'int': 1} | 1,454 |
| Quantity | {'int': 541910} | 0 |
| InvoiceDate | {'datetime': 541910} | 0 |
| Price | {'float': 537406, 'int': 4504} | 0 |
| Customer ID | {'int': 406830, 'NoneType': 135080} | 135,080 |
| Country | {'str': 541910} | 0 |

### Quantity and price signs

| Field | Positive | Zero | Negative | Missing | Unparseable |
|---|---:|---:|---:|---:|---:|
| quantity | 531,286 | 0 | 10,624 | 0 | 0 |
| price | 539,393 | 2,515 | 2 | 0 | 0 |

### Monthly source rows

| Month | Rows | Note |
|---|---:|---|
| 2010-12 | 42,481 |  |
| 2011-01 | 35,147 |  |
| 2011-02 | 27,707 |  |
| 2011-03 | 36,748 |  |
| 2011-04 | 29,916 |  |
| 2011-05 | 37,030 |  |
| 2011-06 | 36,874 |  |
| 2011-07 | 39,518 |  |
| 2011-08 | 35,284 |  |
| 2011-09 | 50,226 |  |
| 2011-10 | 60,742 |  |
| 2011-11 | 84,711 |  |
| 2011-12 | 25,526 | Partial calendar coverage by observed dates |

### Compact examples

Unusual stock codes, codes without digits, and descriptions suggesting non-merchandise entries (samples; not classifications):

```json
{
  "unusual_stock_codes": [
    {
      "code": "85123A",
      "description": "WHITE HANGING HEART T-LIGHT HOLDER"
    },
    {
      "code": "84406B",
      "description": "CREAM CUPID HEARTS COAT HANGER"
    },
    {
      "code": "84029G",
      "description": "KNITTED UNION FLAG HOT WATER BOTTLE"
    },
    {
      "code": "84029E",
      "description": "RED WOOLLY HOTTIE WHITE HEART."
    },
    {
      "code": "POST",
      "description": "POSTAGE"
    },
    {
      "code": "82494L",
      "description": "WOODEN FRAME ANTIQUE WHITE "
    },
    {
      "code": "85099C",
      "description": "JUMBO  BAG BAROQUE BLACK WHITE"
    },
    {
      "code": "84997B",
      "description": "RED 3 PIECE RETROSPOT CUTLERY SET"
    },
    {
      "code": "84997C",
      "description": "BLUE 3 PIECE POLKADOT CUTLERY SET"
    },
    {
      "code": "84519A",
      "description": "TOMATO CHARLIE+LOLA COASTER SET"
    },
    {
      "code": "85183B",
      "description": "CHARLIE & LOLA WASTEPAPER BIN FLORA"
    },
    {
      "code": "85071B",
      "description": "RED CHARLIE+LOLA PERSONAL DOORSIGN"
    }
  ],
  "special_codes": [
    {
      "code": "POST",
      "description": "POSTAGE"
    },
    {
      "code": "D",
      "description": "Discount"
    },
    {
      "code": "DOT",
      "description": "DOTCOM POSTAGE"
    },
    {
      "code": "M",
      "description": "Manual"
    },
    {
      "code": "BANK CHARGES",
      "description": "Bank Charges"
    },
    {
      "code": "S",
      "description": "SAMPLES"
    },
    {
      "code": "AMAZONFEE",
      "description": "AMAZON FEE"
    },
    {
      "code": "m",
      "description": "Manual"
    },
    {
      "code": "POST",
      "description": null
    },
    {
      "code": "DCGSSBOY",
      "description": "BOYS PARTY BAG"
    },
    {
      "code": "DCGSSGIRL",
      "description": "GIRLS PARTY BAG"
    },
    {
      "code": "DOT",
      "description": null
    }
  ],
  "possible_non_merchandise": [
    {
      "code": "POST",
      "description": "POSTAGE"
    },
    {
      "code": "D",
      "description": "Discount"
    },
    {
      "code": "C2",
      "description": "CARRIAGE"
    },
    {
      "code": "DOT",
      "description": "DOTCOM POSTAGE"
    },
    {
      "code": "M",
      "description": "Manual"
    },
    {
      "code": "BANK CHARGES",
      "description": "Bank Charges"
    },
    {
      "code": "m",
      "description": "Manual"
    },
    {
      "code": "22501",
      "description": "reverse 21/5/10 adjustment"
    }
  ]
}
```

## Exact duplicates across sheets

- Year 2009-2010 | Year 2010-2011: 22,202 shared row values; 22,523 matched occurrences using minimum frequency per sheet.

The first sheet has 22,523 rows in December 2010, exactly the number of matched occurrences across sheets. This suggests its December segment is repeated in the second sheet. The exact matching calculation is the evidence; no rows have been removed.

## Suspected problems

- Nonstandard stock codes and blank descriptions may include postage, adjustments, discounts, or data entry artifacts. Code examples alone do not establish a cleaning rule.
- C-prefixed invoices and negative quantities need comparison before cancellation logic is finalized.
- Repeated identical rows may be legitimate repeated line items; neither within-sheet nor cross-sheet matches have been removed.

## Decisions requiring investigation

- Confirm invoice identity across sheets and whether a cancellation can be matched to an earlier purchase.
- Classify non-merchandise codes and decide the treatment of zero prices, missing customer IDs, and duplicates with counted reasons.
- Confirm currency, tax treatment, timestamp timezone, and partial-period handling before reporting business measures.
