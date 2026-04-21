import docx
doc = docx.Document("preuniversityformat.docx")
for i, table in enumerate(doc.tables):
    print(f"Table {i}:")
    for r, row in enumerate(table.rows[:10]): # Only first 10 rows
        cells = [cell.text.strip().replace('\n', ' ') for cell in row.cells]
        print(f"  Row {r}: {cells}")
