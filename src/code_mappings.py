"""
IPUMS code-to-label mappings for human-readable character profiles.
"""

STATE_FIPS = {
    1: "Alabama", 2: "Alaska", 4: "Arizona", 5: "Arkansas", 6: "California",
    8: "Colorado", 9: "Connecticut", 10: "Delaware", 11: "District of Columbia",
    12: "Florida", 13: "Georgia", 15: "Hawaii", 16: "Idaho", 17: "Illinois",
    18: "Indiana", 19: "Iowa", 20: "Kansas", 21: "Kentucky", 22: "Louisiana",
    23: "Maine", 24: "Maryland", 25: "Massachusetts", 26: "Michigan",
    27: "Minnesota", 28: "Mississippi", 29: "Missouri", 30: "Montana",
    31: "Nebraska", 32: "Nevada", 33: "New Hampshire", 34: "New Jersey",
    35: "New Mexico", 36: "New York", 37: "North Carolina", 38: "North Dakota",
    39: "Ohio", 40: "Oklahoma", 41: "Oregon", 42: "Pennsylvania",
    44: "Rhode Island", 45: "South Carolina", 46: "South Dakota", 47: "Tennessee",
    48: "Texas", 49: "Utah", 50: "Vermont", 51: "Virginia", 53: "Washington",
    54: "West Virginia", 55: "Wisconsin", 56: "Wyoming", 72: "Puerto Rico",
}

REGION = {
    11: "New England", 12: "Middle Atlantic",
    21: "East North Central", 22: "West North Central",
    31: "South Atlantic", 32: "East South Central", 33: "West South Central",
    41: "Mountain", 42: "Pacific",
}

METRO = {
    0: "Not identifiable",
    1: "Not in metro area",
    2: "In metro area, central city",
    3: "In metro area, outside central city",
    4: "Central city status unknown",
}

SEX = {
    1: "Male",
    2: "Female",
}

RACE = {
    1: "White",
    2: "Black/African American",
    3: "American Indian/Alaska Native",
    4: "Chinese",
    5: "Japanese",
    6: "Other Asian/Pacific Islander",
    7: "Other race",
    8: "Two major races",
    9: "Three or more major races",
}

HISPAN = {
    0: "Not Hispanic",
    1: "Mexican",
    2: "Puerto Rican",
    3: "Cuban",
    4: "Other Hispanic",
    9: "Not reported",
}

MARST = {
    1: "Married, spouse present",
    2: "Married, spouse absent",
    3: "Separated",
    4: "Divorced",
    5: "Widowed",
    6: "Never married",
}

RELATE = {
    1: "Head/Householder",
    2: "Spouse",
    3: "Child",
    4: "Child-in-law",
    5: "Parent",
    6: "Parent-in-law",
    7: "Sibling",
    8: "Sibling-in-law",
    9: "Grandchild",
    10: "Other relatives",
    11: "Partner/roommate",
    12: "Other non-relatives",
    13: "Institutional inmates",
}

EDUC = {
    0: "N/A or no schooling",
    1: "Nursery school to grade 4",
    2: "Grade 5, 6, 7, or 8",
    3: "Grade 9",
    4: "Grade 10",
    5: "Grade 11",
    6: "Grade 12 (no diploma)",
    7: "High school diploma or GED",
    8: "Some college, no degree",
    9: "Associate's degree",
    10: "Bachelor's degree",
    11: "Master's degree",
    12: "Professional or doctorate degree",
}

EMPSTAT = {
    0: "N/A",
    1: "Employed",
    2: "Unemployed",
    3: "Not in labor force",
}

CLASSWKR = {
    0: "N/A",
    1: "Self-employed",
    2: "Works for wages",
    3: "Unpaid family worker",
}

CITIZEN = {
    0: "N/A",
    1: "Born abroad of American parents",
    2: "Naturalized citizen",
    3: "Not a citizen",
    4: "Not a citizen, but has first papers",
    5: "Foreign born, citizenship status unknown",
}

# Simplified occupation categories (from OCC codes)
OCC_CATEGORIES = {
    (10, 430): "Management",
    (500, 730): "Business and Financial",
    (800, 950): "Computer and Mathematical",
    (1000, 1240): "Architecture and Engineering",
    (1300, 1540): "Life, Physical, and Social Science",
    (1600, 1965): "Community and Social Service",
    (2000, 2060): "Legal",
    (2100, 2170): "Education and Library",
    (2200, 2550): "Arts, Entertainment, Sports, Media",
    (3000, 3540): "Healthcare Practitioners",
    (3600, 3655): "Healthcare Support",
    (3700, 3955): "Protective Service",
    (4000, 4160): "Food Preparation and Serving",
    (4200, 4250): "Building and Grounds Cleaning",
    (4300, 4650): "Personal Care and Service",
    (4700, 4965): "Sales",
    (5000, 5940): "Office and Administrative Support",
    (6005, 6130): "Farming, Fishing, and Forestry",
    (6200, 6765): "Construction and Extraction",
    (6800, 6940): "Installation, Maintenance, Repair",
    (7000, 7630): "Production",
    (7700, 8965): "Transportation and Material Moving",
    (9000, 9750): "Military",
}

# Simplified industry categories (from IND codes)
IND_CATEGORIES = {
    (170, 290): "Agriculture, Forestry, Fishing, Hunting",
    (370, 490): "Mining, Quarrying, Oil and Gas",
    (570, 690): "Utilities",
    (770, 770): "Construction",
    (1070, 3990): "Manufacturing",
    (4070, 4590): "Wholesale Trade",
    (4670, 5790): "Retail Trade",
    (6070, 6390): "Transportation and Warehousing",
    (6470, 6780): "Information",
    (6870, 7190): "Finance and Insurance",
    (7270, 7390): "Real Estate",
    (7460, 7790): "Professional, Scientific, Technical Services",
    (7860, 7860): "Management of Companies",
    (7870, 8470): "Administrative and Support Services",
    (8560, 8690): "Educational Services",
    (8770, 8970): "Health Care and Social Assistance",
    (8980, 9290): "Arts, Entertainment, Recreation",
    (9370, 9590): "Accommodation and Food Services",
    (9670, 9870): "Other Services",
    (9890, 9890): "Public Administration",
    (9920, 9920): "Military",
}


def get_occupation_category(occ_code: int) -> str:
    """Map OCC code to occupation category."""
    if occ_code == 0:
        return "N/A"
    for (low, high), category in OCC_CATEGORIES.items():
        if low <= occ_code <= high:
            return category
    return "Other"


def get_industry_category(ind_code: int) -> str:
    """Map IND code to industry category."""
    if ind_code == 0:
        return "N/A"
    for (low, high), category in IND_CATEGORIES.items():
        if low <= ind_code <= high:
            return category
    return "Other"


def format_income(income: int) -> str:
    """Format income as human-readable string."""
    if income == 9999999:
        return "N/A"
    if income < 0:
        return f"Loss of ${abs(income):,}"
    if income == 0:
        return "No income"
    if income < 1000:
        return f"${income:,}"
    if income < 1_000_000:
        return f"${income:,}"
    return f"${income/1_000_000:.1f}M"
