from __future__ import annotations

from typing import Dict, FrozenSet, List, Mapping, Optional, Tuple

TYPES: FrozenSet[str] = frozenset({
    "Text", "Number", "Boolean", "Date", "DateTime", "Duration", "TimeOfDay",
    "WorkDate", "User", "UserList", "TextList", "RecordList",
})

SPECIAL = "special"

FUNCTIONS: Dict[str, Tuple[str, ...]] = {
    "If": (SPECIAL,),
    "Case": (SPECIAL,),
    "IsNull": ("any -> Boolean",),
    "Nz": (
        "Number -> Number",
        "Duration -> Duration",
        "T, T -> T",
    ),

    "ToText": ("any -> Text",),
    "ToString": ("any -> Text",),
    "ToNumber": ("Text -> Number", "Boolean -> Number", "Number -> Number"),
    "ToBoolean": ("Number -> Boolean", "Text -> Boolean", "Boolean -> Boolean"),
    "ToDate": ("Text -> Date", "DateTime -> Date", "Date -> Date", "WorkDate -> Date"),
    "ToTimestamp": ("Date -> DateTime", "Date, TimeOfDay -> DateTime",
                    "DateTime -> DateTime"),
    "ToTimeOfDay": ("Text -> TimeOfDay", "DateTime -> TimeOfDay",
                    "TimeOfDay -> TimeOfDay"),
    "ToUnixTime": ("Date -> Number", "DateTime -> Number"),
    "ToWorkDate": ("Date -> WorkDate",),
    "ToFormattedText": (
        "Number, Text -> Text",
        "Number, Text, Number -> Text",
        "Date, Text -> Text",
        "DateTime, Text -> Text",
        "Duration, Text -> Text",
    ),
    "HTMLToText": ("Text -> Text",),

    "Round": ("Number -> Number", "Number, Number -> Number",
              "Duration, Duration -> Duration"),
    "Ceil": ("Number -> Number", "Number, Number -> Number",
             "Duration, Duration -> Duration"),
    "Floor": ("Number -> Number", "Number, Number -> Number",
              "Duration, Duration -> Duration"),
    "Int": ("Number -> Number",),
    "Frac": ("Number -> Number",),
    "Abs": ("Number -> Number", "Duration -> Duration"),
    "Mod": ("Number, Number -> Number", "Duration, Duration -> Duration"),
    "Rem": ("Number, Number -> Number", "Duration, Duration -> Duration"),
    "Sqrt": ("Number -> Number",),
    "Exp": ("Number -> Number",),
    "Ln": ("Number -> Number",),
    "Log": ("Number -> Number",),
    "PV": ("Number, Number, Number -> Number",
           "Number, Number, Number, Number -> Number"),

    "Sum": ("Number... -> Number", "Duration... -> Duration"),
    "Average": (
        "Number... -> Number", "Date... -> Date", "DateTime... -> DateTime",
        "Duration... -> Duration", "TimeOfDay... -> TimeOfDay",
        "RecordList, Number -> Number",
    ),
    "Max": ("T... -> T", "RecordList, Number -> Number"),
    "Min": ("T... -> T", "RecordList, Number -> Number"),
    "Median": ("Number... -> Number", "RecordList, Number -> Number"),
    "StDev": ("Number... -> Number", "RecordList, Number -> Number"),
    "Count": ("any... -> Number",),

    "Left": ("Text, Number -> Text", "Text, Text -> Text"),
    "Right": ("Text, Number -> Text", "Text, Text -> Text"),
    "NotLeft": ("Text, Number -> Text", "Text, Text -> Text"),
    "NotRight": ("Text, Number -> Text", "Text, Text -> Text"),
    "Mid": ("Text, Number, Number -> Text",),
    "Part": ("Text, Number, Text -> Text",),
    "Length": ("Text -> Number",),
    "Find": ("Text, Text -> Number",),
    "Contains": ("Text, Text -> Boolean", "TextList, Text -> Boolean",
                 "UserList, User -> Boolean"),
    "Begins": ("Text, Text -> Boolean",),
    "Ends": ("Text, Text -> Boolean",),
    "Upper": ("Text -> Text",),
    "Lower": ("Text -> Text",),
    "Trim": ("Text -> Text",),
    "PadLeft": ("Text, Number, Text -> Text",),
    "PadRight": ("Text, Number, Text -> Text",),
    "SearchAndReplace": ("Text, Text, Text -> Text",),
    "List": ("Text, Text... -> Text",),
    "RegexMatch": ("Text, Text -> Boolean",),
    "RegexExtract": ("Text, Text -> Text",),
    "RegexReplace": ("Text, Text, Text -> Text",),
    "RemoveNewlineCharacters": ("Text -> Text",),
    "URLEncode": ("any -> Text",),
    "URLDecode": ("Text -> Text",),
    "Base64Encode": ("Text -> Text",),
    "Base64Decode": ("Text -> Text",),
    "QB32Encode": ("Number -> Text",),
    "QB32Decode": ("Text -> Number",),
    "SHA256": ("Text -> Text",),

    "Split": ("Text -> TextList", "Text, Text -> TextList"),
    "Join": ("TextList, Text -> Text",),
    "Size": ("TextList -> Number", "RecordList -> Number"),

    "Weeks": ("Number -> Duration",),
    "Days": ("Number -> Duration",),
    "Hours": ("Number -> Duration",),
    "Minutes": ("Number -> Duration",),
    "Seconds": ("Number -> Duration",),
    "MSeconds": ("Number -> Duration",),
    "ToWeeks": ("Duration -> Number",),
    "ToDays": ("Duration -> Number",),
    "ToHours": ("Duration -> Number",),
    "ToMinutes": ("Duration -> Number",),
    "ToSeconds": ("Duration -> Number",),
    "ToMSeconds": ("Duration -> Number",),

    "Today": (" -> Date",),
    "Now": (" -> DateTime",),
    "Date": ("Number, Number, Number -> Date",),
    "Year": ("Date -> Number",),
    "Month": ("Date -> Number",),
    "Day": ("Date -> Number",),
    "DayOfWeek": ("Date -> Number",),
    "DayOfYear": ("Date -> Number",),
    "WeekOfYear": ("Date -> Number", "DateTime -> Number"),
    "NameOfDay": ("Date -> Text",),
    "NameOfMonth": ("Number -> Text", "Date -> Text", "DateTime -> Text"),
    "AdjustMonth": ("Date, Number -> Date",),
    "AdjustYear": ("Date, Number -> Date",),
    "FirstDayOfWeek": ("Date -> Date",),
    "LastDayOfWeek": ("Date -> Date",),
    "FirstDayOfMonth": ("Date -> Date",),
    "LastDayOfMonth": ("Date -> Date",),
    "FirstDayOfYear": ("Date -> Date",),
    "LastDayOfYear": ("Date -> Date",),
    "FirstDayOfPeriod": ("Date, Duration, Date -> Date",),
    "LastDayOfPeriod": ("Date, Duration, Date -> Date",),
    "NextDayOfWeek": ("Date, Number -> Date",),
    "PrevDayOfWeek": ("Date, Number -> Date",),
    "IsWeekday": ("Date -> Boolean",),
    "ToWeekdayN": ("Date -> Date",),
    "ToWeekdayP": ("Date -> Date",),
    "WeekdayAdd": ("Date, Number -> Date", "WorkDate, Number -> WorkDate"),
    "WeekdaySub": ("Date, Date -> Number",),
    "WorkdayAdd": ("WorkDate, Number -> WorkDate",),
    "IsLeapYear": ("Date -> Boolean", "Number -> Boolean"),
    "IsLeapDay": ("Date -> Boolean",),

    "Hour": ("TimeOfDay -> Number",),
    "Minute": ("TimeOfDay -> Number",),
    "Second": ("TimeOfDay -> Number",),
    "MSecond": ("TimeOfDay -> Number",),

    "User": (" -> User",),
    "ToUser": ("Text -> User",),
    "ToUserList": ("User|UserList... -> UserList",),
    "UserToName": ("User -> Text", "User, Text -> Text"),
    "UserToEmail": ("User -> Text",),
    "UserToID": ("User -> Text",),
    "UserListToNames": ("UserList -> Text", "UserList, Text -> Text"),
    "UserListToEmails": ("UserList -> Text",),
    "UserListToIDs": ("UserList -> Text",),
    "Includes": ("UserList, UserList... -> Boolean",),
    "IsUserEmail": ("Text -> Boolean",),
    "UserRoles": ("Text -> TextList",),
    "AppID": (" -> Text",),
    "Dbid": (" -> Text",),
    "URLRoot": (" -> Text",),
    "Rurl": (" -> Text",),
    "GetAccessKey": (" -> Text",),
    "GetFieldProperty": ("Number, Text -> any",),

    "GetRecords": ("Text -> RecordList", "Text, Text -> RecordList"),
    "GetRecord": ("Number -> RecordList", "Number, Text -> RecordList"),
    "GetRecordByUniqueField": ("Text, Number -> RecordList",
                               "Text, Number, Text -> RecordList"),
    "SumValues": ("RecordList, Number -> Number",),
    "GetFieldValues": ("RecordList, Number -> TextList",),
}

NOT_FUNCTIONS: Dict[str, str] = {
    "ifs": "If(c1, r1, c2, r2, else) - If takes any number of pairs",
    "iif": "If(c, a, b)",
    "elseif": "more condition/result pairs in one If(...)",
    "switch": "Case(x, v1, r1, v2, r2, else)",
    "choose": "Case(i, 1, a, 2, b, 3, c)",
    "coalesce": "Nz(a, b) for Number, Date, Date/Time and Duration; for text If(Trim(a) = \"\", b, a)",
    "ifnull": "Nz(a, b); for text If(Trim(a) = \"\", b, a)",
    "nvl": "Nz(a, b); for text If(Trim(a) = \"\", b, a)",
    "isblank": "Trim([x]) = \"\" for text, IsNull([x]) for other types",
    "isempty": "Trim([x]) = \"\" for text, IsNull([x]) for other types",
    "isnotnull": "not IsNull([x])",
    "isnumber": "RegexMatch([x], \"^-?[0-9]+(\\\\.[0-9]+)?$\")",
    "concatenate": "a & b",
    "concat": "a & b",
    "textjoin": "List(\",\", a, b) - it skips blanks",
    "len": "Length(t)",
    "substring": "Mid(t, start, count) - 1-based",
    "substr": "Mid(t, start, count) - 1-based",
    "replace": "SearchAndReplace(t, find, replace)",
    "substitute": "SearchAndReplace(t, find, replace)",
    "indexof": "Find(t, s) - 1-based, 0 when absent",
    "instr": "Find(t, s) - 1-based, 0 when absent",
    "search": "Find(t, s) - 1-based, 0 when absent",
    "startswith": "Begins(t, prefix)",
    "endswith": "Ends(t, suffix)",
    "proper": "Upper(Left(t, 1)) & Lower(NotLeft(t, 1))",
    "titlecase": "Upper(Left(t, 1)) & Lower(NotLeft(t, 1))",
    "tolower": "Lower(t)",
    "toupper": "Upper(t)",
    "lcase": "Lower(t)",
    "ucase": "Upper(t)",
    "ltrim": "Trim(t)",
    "rtrim": "Trim(t)",
    "rept": "no equivalent; PadLeft(\"\", n, t) for one character",
    "repeat": "no equivalent; PadLeft(\"\", n, t) for one character",
    "char": "the literal character, or \"\\n\" for a line break",
    "chr": "the literal character, or \"\\n\" for a line break",
    "text": "ToText(x), or ToFormattedText(n, \"comma_dot\", 3)",
    "format": "ToFormattedText(n, \"comma_dot\", 3)",
    "hyperlink": "a URL formula field, or Rich Text \"<a href='\" & url & \"'>\" & label & \"</a>\"",
    "value": "ToNumber(t)",
    "tointeger": "Int(ToNumber(t))",
    "number": "ToNumber(t)",
    "parseint": "ToNumber(t)",
    "tocurrency": "a Currency formula field that returns the number",
    "power": "x ^ y",
    "pow": "x ^ y",
    "trunc": "Int(x) - truncates toward zero",
    "truncate": "Int(x) - truncates toward zero",
    "roundup": "Ceil(x, 0.01) - the second argument is a step",
    "rounddown": "Floor(x, 0.01) - the second argument is a step",
    "sign": "If(x > 0, 1, x < 0, -1, 0)",
    "avg": "Average(...)",
    "mean": "Average(...)",
    "sumif": "SumValues(GetRecords(\"{fid.EX.'v'}\"), fid)",
    "sumifs": "SumValues(GetRecords(\"{fid.EX.'v'}\"), fid)",
    "countif": "Size(GetRecords(\"{fid.EX.'v'}\"))",
    "countifs": "Size(GetRecords(\"{fid.EX.'v'}\"))",
    "vlookup": "a relationship and a lookup field, or a formula query",
    "xlookup": "a relationship and a lookup field, or a formula query",
    "lookup": "a relationship and a lookup field, or a formula query",
    "index": "a relationship and a lookup field, or a formula query",
    "match": "a relationship and a lookup field, or a formula query",
    "datediff": "ToDays(later - earlier)",
    "datedif": "ToDays(later - earlier)",
    "dateadd": "d + Days(n), AdjustMonth(d, m) or AdjustYear(d, y)",
    "adddays": "d + Days(n)",
    "addmonths": "AdjustMonth(d, n)",
    "addmonth": "AdjustMonth(d, n)",
    "addyears": "AdjustYear(d, n)",
    "addyear": "AdjustYear(d, n)",
    "addweeks": "d + Weeks(n)",
    "addhours": "t + Hours(n)",
    "addminutes": "t + Minutes(n)",
    "addseconds": "t + Seconds(n)",
    "adjustmonths": "AdjustMonth(d, n) - singular",
    "adjustyears": "AdjustYear(d, n) - singular",
    "monthsbetween": "(Year(b) - Year(a)) * 12 + Month(b) - Month(a)",
    "daysbetween": "ToDays(b - a)",
    "edate": "AdjustMonth(d, m)",
    "eomonth": "LastDayOfMonth(d)",
    "networkdays": "WeekdaySub(later, earlier)",
    "workday": "WeekdayAdd(d, n)",
    "weekday": "DayOfWeek(d) - Sunday is 0",
    "weeknum": "WeekOfYear(d)",
    "isoweeknum": "WeekOfYear(d)",
    "quarter": "Ceil(Month(d) / 3)",
    "monthname": "NameOfMonth(m)",
    "dayname": "NameOfDay(d)",
    "toduration": "Days(n), Hours(n), Minutes(n) and the like",
    "duration": "Days(n), Hours(n), Minutes(n) and the like",
    "todatetime": "ToTimestamp(ToDate(t)) or ToTimestamp(d, t)",
    "datetime": "ToTimestamp(d, t)",
    "datevalue": "ToDate(t)",
    "timevalue": "ToTimeOfDay(t)",
    "totime": "ToTimeOfDay(t)",
    "currentdate": "Today()",
    "getdate": "Today() or Now()",
    "currentuser": "User()",
    "username": "UserToName(User())",
    "useremail": "UserToEmail(User())",
    "has": "Contains([Multi-select field], \"x\")",
    "getfieldvalue": "GetFieldValues(records, fid)",
}

VARIABLE_TYPES: Dict[str, str] = {
    "text": "Text",
    "number": "Number",
    "bool": "Boolean",
    "boolean": "Boolean",
    "date": "Date",
    "datetime": "DateTime",
    "duration": "Duration",
    "timeofday": "TimeOfDay",
    "user": "User",
    "userlist": "UserList",
    "textlist": "TextList",
    "recordlist": "RecordList",
    "workdate": "WorkDate",
}

FIELD_TYPES: Dict[str, str] = {
    "Text": "Text",
    "TextMultiline": "Text",
    "TextMultipleChoice": "Text",
    "RichText": "Text",
    "Email": "Text",
    "URL": "Text",
    "PhoneNumber": "Text",
    "Address": "Text",
    "AddressStreet": "Text",
    "AddressCity": "Text",
    "AddressState": "Text",
    "AddressPostalCode": "Text",
    "AddressCountry": "Text",
    "FileAttachment": "Text",
    "Predecessor": "Text",
    "ReportLink": "Text",
    "Number": "Number",
    "Numeric": "Number",
    "Currency": "Number",
    "Percent": "Number",
    "Rating": "Number",
    "RecordID": "Number",
    "Checkbox": "Boolean",
    "Date": "Date",
    "DateTime": "DateTime",
    "DateCreated": "DateTime",
    "DateModified": "DateTime",
    "TimeOfDay": "TimeOfDay",
    "Duration": "Duration",
    "WorkDate": "WorkDate",
    "User": "User",
    "RecordOwner": "User",
    "LastModifiedBy": "User",
    "ListUser": "UserList",
    "MultiselectText": "TextList",
}

RESULT_TYPES: Dict[str, str] = {
    "Text": "Text",
    "RichText": "Text",
    "URL": "Text",
    "Email": "Text",
    "PhoneNumber": "Text",
    "Numeric": "Number",
    "Number": "Number",
    "Currency": "Number",
    "Percent": "Number",
    "NumericPercent": "Number",
    "NumericCurrency": "Number",
    "Rating": "Number",
    "Checkbox": "Boolean",
    "Date": "Date",
    "DateTime": "DateTime",
    "Duration": "Duration",
    "TimeOfDay": "TimeOfDay",
    "WorkDate": "WorkDate",
    "User": "User",
    "ListUser": "UserList",
    "MultiselectText": "TextList",
}


class Overload:

    __slots__ = ("args", "repeats", "returns")

    def __init__(self, args: Tuple[FrozenSet[str], ...], repeats: bool, returns: str):
        self.args = args
        self.repeats = repeats
        self.returns = returns

    def arity(self) -> str:
        if self.repeats:
            return f"{len(self.args)} or more"
        return str(len(self.args))


def parse_signature(text: str) -> Overload:
    params, _, returns = text.partition("->")
    returns = returns.strip()
    args: List[FrozenSet[str]] = []
    repeats = False
    params = params.strip()
    if params:
        pieces = [p.strip() for p in params.split(",")]
        for index, piece in enumerate(pieces):
            if piece.endswith("..."):
                if index != len(pieces) - 1:
                    raise ValueError(f"only the last argument may repeat: {text!r}")
                repeats = True
                piece = piece[:-3]
            args.append(frozenset(t.strip() for t in piece.split("|")))
    for accepted in args:
        for name in accepted:
            if name not in TYPES and name not in ("any", "T"):
                raise ValueError(f"unknown type {name!r} in {text!r}")
    if returns not in TYPES and returns not in ("any", "T"):
        raise ValueError(f"unknown result type {returns!r} in {text!r}")
    return Overload(tuple(args), repeats, returns)


_BY_LOWER: Dict[str, str] = {name.lower(): name for name in FUNCTIONS}
_PARSED: Dict[str, Tuple[Overload, ...]] = {}


def canonical_name(name: str) -> Optional[str]:
    return _BY_LOWER.get(name.lower())


def overloads(name: str) -> Tuple[Overload, ...]:
    canonical = canonical_name(name)
    if canonical is None:
        return ()
    if canonical not in _PARSED:
        _PARSED[canonical] = tuple(
            parse_signature(sig) for sig in FUNCTIONS[canonical] if sig != SPECIAL
        )
    return _PARSED[canonical]


def replacement_for(name: str) -> Optional[str]:
    return NOT_FUNCTIONS.get(name.lower())


def kind_result_type(qbl_type: str) -> Optional[str]:
    parts = qbl_type.split("::")
    if len(parts) == 4 and parts[0] == "QB" and parts[1] == "Field" and parts[3] == "Formula":
        return RESULT_TYPES.get(parts[2])
    if len(parts) == 4 and parts[:2] == ["QB", "Report"] and parts[2] in ("Formula", "SummaryFormula"):
        return RESULT_TYPES.get(parts[3])
    if qbl_type.endswith("::Condition::FormulaIsTrue"):
        return "Boolean"
    return None


def field_formula_type(qbl_type: str) -> Optional[str]:
    parts = qbl_type.split("::")
    if len(parts) < 3 or parts[0] != "QB" or parts[1] != "Field":
        return None
    if len(parts) == 4 and parts[3] == "Formula":
        return RESULT_TYPES.get(parts[2])
    if len(parts) == 3:
        return FIELD_TYPES.get(parts[2])
    return None


__all__ = [
    "FIELD_TYPES", "FUNCTIONS", "NOT_FUNCTIONS", "Overload", "RESULT_TYPES",
    "SPECIAL", "TYPES", "VARIABLE_TYPES", "canonical_name", "field_formula_type",
    "kind_result_type", "overloads", "parse_signature", "replacement_for",
]
