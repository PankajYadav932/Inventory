import sqlite3
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


# main functioning for shop's inventry management
def main():
    # Create Shop
    shop = Shop("My Shop")

    # Main Loop for User Interaction
    while True:
        print("\n1. Add Item")
        print("2. Sell Item")
        print("3. Display Inventory")
        print("4. GST Report")
        print("5. Exit")

        # Get user choice & perform action accordingly
        choice = input("Choose an option: ").strip()

        if choice == '1':
            item_name = input("Enter item name: ").strip().lower()
            quantity = int(input("Enter quantity: "))
            price = float(input("Enter price per item: "))

            result = add_item(shop, item_name, quantity, price)
            print("Existing item updated" if result == "updated" else "New item added")

        elif choice == '2':
            item_name = input("Enter item name: ").strip().lower()
            sell_qty = int(input("Enter quantity: "))

            # Discount options
            print("\nApply Discount?")
            print("1. Percentage (%)")
            print("2. Flat Amount (₹)")
            print("3. No Discount")

            d_choice = input("Choose discount type: ").strip()
            discount = 0

            if d_choice == "1":
                percent = float(input("Enter discount percentage: "))
                discount = percent
            elif d_choice == "2":
                discount = float(input("Enter discount amount: ₹"))

            bill = sell_item(shop, item_name, sell_qty, discount)

            if bill is None:
                print("Item not found or insufficient stock")
            else:
                print("\n -------- BILL --------")
                print(f"Shop        : {shop.name}")
                print(f"Item        : {item_name}")
                print(f"Qty         : {sell_qty}")
                print(f"Subtotal    : ₹{bill['subtotal']:.2f}")
                print(f"Discount    : ₹{bill['discount']:.2f}")
                print(f"GST 18%     : ₹{bill['gst']:.2f}")
                print(f"TOTAL       : ₹{bill['total']:.2f}")
                print("Bill saved as PDF")

        elif choice == '3':
            display_inventory()

        elif choice == '4':
            gst_report(shop)
            save_gst_report_pdf(shop)
            print("GST report saved as PDF")

        elif choice == '5':
            print("Exiting...")
            break                   # Exit the loop and program
        else:
            print("Invalid choice, please try again.")


# Shop Class to hold shop details
class Shop:
    def __init__(self, name):
        self.name = name


# GST rate
GST_RATE = 0.18   # 18%


# ---------------- DATABASE SETUP ----------------

conn = sqlite3.connect("shop.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT UNIQUE,
    quantity INTEGER,
    price REAL
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT,
    qty INTEGER,
    subtotal REAL,
    discount REAL,
    gst REAL,
    total REAL,
    date TEXT
)
""")

conn.commit()


# Function to add item to inventory
def add_item(shop, item_name, quantity, price):
    cursor.execute("SELECT quantity FROM items WHERE name=?", (item_name,))
    row = cursor.fetchone()

    if row:
        cursor.execute(
            "UPDATE items SET quantity=?, price=? WHERE name=?",
            (row[0] + quantity, price, item_name)
        )
        conn.commit()
        return "updated"
    else:
        cursor.execute(
            "INSERT INTO items (name, quantity, price) VALUES (?, ?, ?)",
            (item_name, quantity, price)
        )
        conn.commit()
        return "added"


# Function to sell item from inventory (WITH DISCOUNT + PDF BILL)
def sell_item(shop, item_name, sell_qty, discount=0):
    cursor.execute("SELECT quantity, price FROM items WHERE name=?", (item_name,))
    row = cursor.fetchone()

    if not row or row[0] < sell_qty:
        return None

    quantity, price = row
    subtotal = price * sell_qty

    # Handle percentage or flat discount
    if discount < 1:
        discount_amount = subtotal * discount
    else:
        discount_amount = discount

    discounted_amount = subtotal - discount_amount
    gst = discounted_amount * GST_RATE
    total = discounted_amount + gst

    # Update stock
    cursor.execute(
        "UPDATE items SET quantity=? WHERE name=?",
        (quantity - sell_qty, item_name)
    )

    # Save bill in database
    cursor.execute("""
        INSERT INTO bills (item_name, qty, subtotal, discount, gst, total, date)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        item_name, sell_qty, subtotal, discount_amount, gst, total,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    conn.commit()

    bill_id = cursor.lastrowid
    save_bill_pdf(shop, bill_id, item_name, sell_qty, price,
                  subtotal, discount_amount, gst, total)

    return {
        "subtotal": subtotal,
        "discount": discount_amount,
        "gst": gst,
        "total": total
    }


# Function to display inventory
def display_inventory():
    print("\n Inventory")
    print("-" * 40)

    cursor.execute("SELECT * FROM items")
    items = cursor.fetchall()

    if not items:
        print("Inventory is empty")
        return

    for item in items:
        print(
            f"ID: {item[0]} | "
            f"Name: {item[1]} | "
            f"Qty: {item[2]} | "
            f"Price: ₹{item[3]}"
        )


# Function to display GST report
def gst_report(shop):
    cursor.execute("SELECT SUM(gst) FROM bills")
    total_gst = cursor.fetchone()[0] or 0.0

    print("\n -------- GST REPORT --------")
    print(f"Shop Name           : {shop.name}")
    print(f"GST Rate            : {GST_RATE * 100}%")
    print(f"Total GST Collected : ₹{total_gst:.2f}")
    print("------------------------------")


# Function to save bill as PDF real world invoice format
def save_bill_pdf(shop, bill_id, item_name, qty, price,
                  subtotal, discount, gst, total):

    file_name = f"bill_{bill_id}.pdf"
    c = canvas.Canvas(file_name, pagesize=A4)

    width, height = A4
    y = height - 50

    # Header
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width / 2, y, "TAX INVOICE")
    y -= 30

    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Shop Name : {shop.name}")
    c.drawRightString(width - 50, y, f"Bill No : {bill_id}")
    y -= 15

    c.drawString(50, y, f"Date      : {datetime.now().strftime('%d-%m-%Y %H:%M')}")
    y -= 30

    # Table Header
    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, y, "Item")
    c.drawString(250, y, "Qty")
    c.drawString(300, y, "Rate")
    c.drawString(380, y, "Amount")
    y -= 10

    c.line(50, y, width - 50, y)
    y -= 15

    # Item row
    c.setFont("Helvetica", 10)
    c.drawString(50, y, item_name)
    c.drawString(250, y, str(qty))
    c.drawString(300, y, f"₹{price:.2f}")
    c.drawString(380, y, f"₹{subtotal:.2f}")
    y -= 25

    # Summary
    c.line(50, y, width - 50, y)
    y -= 20

    c.drawRightString(400, y, "Subtotal:")
    c.drawRightString(width - 50, y, f"₹{subtotal:.2f}")
    y -= 15

    c.drawRightString(400, y, "Discount:")
    c.drawRightString(width - 50, y, f"- ₹{discount:.2f}")
    y -= 15

    c.drawRightString(400, y, "GST (18%):")
    c.drawRightString(width - 50, y, f"₹{gst:.2f}")
    y -= 15

    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(400, y, "TOTAL:")
    c.drawRightString(width - 50, y, f"₹{total:.2f}")
    y -= 40

    # Footer
    c.setFont("Helvetica-Oblique", 9)
    c.drawCentredString(width / 2, y, "Thank you, Visit Again!")

    c.save()

# Function to save GST report as PDF
def save_gst_report_pdf(shop):
    cursor.execute("SELECT SUM(gst) FROM bills")
    total_gst = cursor.fetchone()[0] or 0.0

    file_name = "gst_report.pdf"
    c = canvas.Canvas(file_name, pagesize=A4)

    width, height = A4
    y = height - 50

    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width / 2, y, "GST REPORT")
    y -= 40

    c.setFont("Helvetica", 11)
    c.drawString(50, y, f"Shop Name : {shop.name}")
    y -= 20

    c.drawString(50, y, f"GST Rate  : {GST_RATE * 100}%")
    y -= 20

    c.drawString(50, y, f"Report Date : {datetime.now().strftime('%d-%m-%Y')}")
    y -= 30

    c.line(50, y, width - 50, y)
    y -= 30

    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, f"Total GST Collected : ₹{total_gst:.2f}")

    y -= 40
    c.setFont("Helvetica-Oblique", 9)
    c.drawCentredString(width / 2, y, "This is a system generated GST report.")

    c.save()




if __name__ == "__main__":
    main()
