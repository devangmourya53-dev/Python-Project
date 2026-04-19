import tkinter as tk
from tkinter import messagebox
from pymongo import MongoClient
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# ------------------ MongoDB Setup ------------------
client = MongoClient("mongodb://localhost:27017/")
db = client["student_db"]
collection = db["students"]

# ------------------ Functions ------------------

def add_data():
    try:
        name = name_entry.get()
        marks = int(marks_entry.get())

        if name == "":
            messagebox.showerror("Error", "Name cannot be empty")
            return

        collection.insert_one({"name": name, "marks": marks})

        messagebox.showinfo("Success", "Data Added Successfully")
        name_entry.delete(0, tk.END)
        marks_entry.delete(0, tk.END)

    except:
        messagebox.showerror("Error", "Invalid Input")


def get_data():
    return list(collection.find({}, {"_id": 0}))


def analyze_data():
    data = get_data()

    if len(data) == 0:
        messagebox.showerror("Error", "No Data Found")
        return

    df = pd.DataFrame(data)

    avg = np.mean(df["marks"])
    highest = np.max(df["marks"])
    lowest = np.min(df["marks"])

    result_label.config(
        text=f"Average: {avg:.2f}   Highest: {highest}   Lowest: {lowest}"
    )


def show_graph():
    data = get_data()

    if len(data) == 0:
        messagebox.showerror("Error", "No Data Found")
        return

    df = pd.DataFrame(data)

    names = df["name"]
    marks = df["marks"]

    plt.figure()
    plt.bar(names, marks)
    plt.xlabel("Students")
    plt.ylabel("Marks")
    plt.title("Student Performance")
    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.show()


def clear_data():
    collection.delete_many({})
    messagebox.showinfo("Success", "All Data Deleted")


# ------------------ GUI ------------------

root = tk.Tk()
root.title("Student Performance Analyzer")
root.geometry("400x350")

tk.Label(root, text="Student Performance Analyzer", font=("Arial", 14, "bold")).pack(pady=10)

tk.Label(root, text="Enter Name").pack()
name_entry = tk.Entry(root)
name_entry.pack()

tk.Label(root, text="Enter Marks").pack()
marks_entry = tk.Entry(root)
marks_entry.pack()

tk.Button(root, text="Add Data", command=add_data).pack(pady=5)
tk.Button(root, text="Analyze Data", command=analyze_data).pack(pady=5)
tk.Button(root, text="Show Graph", command=show_graph).pack(pady=5)
tk.Button(root, text="Clear All Data", command=clear_data).pack(pady=5)

result_label = tk.Label(root, text="", fg="blue")
result_label.pack(pady=10)

root.mainloop()