(FileName as text, ColumnTypes as list) as table =>
let
    Source = Csv.Document(
        File.Contents(ExportFolder & Character.FromNumber(92) & FileName),
        [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, ColumnTypes, "en-US")
in
    Typed
