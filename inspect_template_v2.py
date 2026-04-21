import docx
doc = docx.Document("preuniversityformat.docx")
with open("template_info.txt", "w", encoding="utf-8") as f:
    for i, table in enumerate(doc.tables):
        f.write(f"Table {i}:\n")
        for r, row in enumerate(table.rows):
            cells = [cell.text.strip().replace('\n', ' ') for cell in row.cells]
            f.write(f"  Row {r}: {cells}\n")
        f.write("\n")
