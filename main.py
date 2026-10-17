import json
import time

def search_products(products, search):
    for product in products:
        if search.lower() in product["name"].lower():
            print()
            print(product['name'])
            print(f"Price: ${product['price']}")
            print(f"Retailer: {product['retailer']}")

def add_product(products):

    name = input("\nEnter product name: ")

    while True:
        try:
            price = float(input("Enter price of product: "))
            break
        except ValueError:
            print("Invalid input. Please enter a valid number for the price.")
            
    retailer = input("Enter retailer of this product: ")
    new_product = {
        "name": name,
        "price": price,
        "retailer": retailer
    }
    products.append(new_product)
    print("Product added")
    save_products(products)

def save_products(products):
    with open("products.json", "w") as file:
        json.dump(products, file, indent=4)

def load_products():
    with open("products.json", "r") as file:
        return json.load(file)

def display_products(products):
    for product in products:
        print()
        print(f"Product: {product['name']}")
        print(f"Price: ${product['price']}")
        print(f"Retailer: {product['retailer']}")

def update_price(products):
    search = input("What product do you want to update? ")

    for product in products:
        if search.lower() in product["name"].lower():

            old_price = product["price"]

            print(f"Current price: ${old_price}")
            
            
            while True:
                try:
                    new_price = float(input("Enter new price: "))
                    break
                except ValueError:
                    print("Invalid input. Please enter a valid number for the price.")
            product["price"] = new_price
            product["price_history"].append(new_price)

            difference = new_price - old_price
            if difference < 0:
                print(f"Price decreased by ${abs(difference)}")
            elif difference > 0:
                print(f"Price increased by ${difference}")

            else:
                print("Price remains the same.")

            save_products(products)

            print("Price updated successfully.")
            return
    print("Product not found.")

def show_price_history(products):
    search = input("What product do you want to check? ")

    for product in products:
        if search.lower() in product["name"].lower():
            history = product ["price_history"]

            current_price = product["price"]
            lowest_price = min(history)
            highest_price = max(history)

            savings = highest_price - current_price

            print()
            print(f"Product: {product['name']}")
            print(f"Current Price: ${product['price']:.2f}")
            print(f"Lowest Price: ${min(history):.2f}")
            print(f"Highest Price: ${max(history):.2f}")

            if savings > 0:
                print(f"You can save ${savings:.2f} if you buy now!")
            elif savings == 0:
                print("No savings available.")
            else:
                print(f"Current price is ${abs(savings):.2f} higher than the highest price.")

            return
        
    print("Product not found.")
        
products = load_products()

while True:
    print()
    print("-----------------------")
    print("   PC Price Tracker")      
    print("-----------------------")
    print("1. Search all products")
    print("2. Add a product")
    print("3. View all products")
    print("4. Update product price")
    print("5. Show price history")
    print("6. Exit")

    choice = int(input("Provide an input: "))

    if choice == 1:
        search = input("What product are you looking for?: ")
        search_products(products, search)
        time.sleep(2)
        
    elif choice == 2:
        add_product(products)
        time.sleep(2)

    elif choice == 3:
        display_products(products)
        time.sleep(2)

    elif choice == 4:
        update_price(products)
        time.sleep(2)

    elif choice == 5:
        show_price_history(products)
        time.sleep(2)

    elif choice == 6:
        break
    
    else:
        print("Invalid input please re-enter: ")