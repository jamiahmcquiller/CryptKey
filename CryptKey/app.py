import tkinter as tk
from tkinter import messagebox
from duo_universal.client import Client, DuoException
import config  # Ensure config.py contains the required Duo settings

# Initialize Duo client from config.py values
try:
    duo_client = Client(
        client_id=config.CLIENT_ID,
        client_secret=config.CLIENT_SECRET,
        host=config.API_HOSTNAME,
        redirect_uri=config.REDIRECT_URI,
        duo_certs=config.DUO_CERTS,
        http_proxy=config.HTTP_PROXY,
    )
except DuoException as e:
    print("*** Duo config error. Verify the values in config.py are correct ***")
    raise e

# Duo fail mode for handling 2FA unavailability
duo_failmode = config.FAILMODE

# Define the main application class
class CryptKeyApp:
    def __init__(self, root):
        self.root = root
        self.root.title("CryptKey")
        self.root.geometry("300x200")
        
        # Username and Password Fields
        tk.Label(root, text="Username:", font=("Arial", 12)).pack(pady=10)
        self.username_entry = tk.Entry(root, width=30)
        self.username_entry.pack()

        tk.Label(root, text="Password:", font=("Arial", 12)).pack(pady=10)
        self.password_entry = tk.Entry(root, show="*", width=30)
        self.password_entry.pack()

        # Login Button
        login_button = tk.Button(root, text="Login", font=("Arial", 12), command=self.login)
        login_button.pack(pady=20)

    def login(self):
        # Get username and password
        username = self.username_entry.get()
        password = self.password_entry.get()

        if not password:
            messagebox.showwarning("Warning", "Missing password")
            return

        try:
            duo_client.health_check()
        except DuoException:
            if duo_failmode.upper() == "OPEN":
                messagebox.showinfo("Info", "Login 'Successful', but 2FA Not Performed.")
                return
            else:
                messagebox.showerror("Error", "2FA Unavailable.")
                return

        # Generate 2FA state and open the 2FA prompt
        state = duo_client.generate_state()
        prompt_uri = duo_client.create_auth_url(username, state)
        self.show_2fa_prompt(username, prompt_uri)

    def show_2fa_prompt(self, username, prompt_uri):
        # Create a new Toplevel window for 2FA prompt
        self.prompt_window = tk.Toplevel(self.root)
        self.prompt_window.title("2FA Authentication")
        self.prompt_window.geometry("300x150")

        # Display username and a 2FA instruction message
        tk.Label(self.prompt_window, text=f"User: {username}", font=("Arial", 12)).pack(pady=10)
        tk.Label(self.prompt_window, text="Waiting for 2FA confirmation...", font=("Arial", 10)).pack()

        # Approve and Deny buttons
        approve_button = tk.Button(self.prompt_window, text="Approve", font=("Arial", 10), command=self.approve_2fa)
        approve_button.pack(side="left", padx=20, pady=20)

        deny_button = tk.Button(self.prompt_window, text="Deny", font=("Arial", 10), command=self.deny_2fa)
        deny_button.pack(side="right", padx=20, pady=20)

        # Display the 2FA URL
        messagebox.showinfo("2FA URL", f"Please open this URL to complete 2FA:\n{prompt_uri}")

    def approve_2fa(self):
        # Simulate a successful 2FA result
        self.prompt_window.destroy()
        messagebox.showinfo("2FA Status", "2FA Approved. Login successful!")
        # Additional actions can be added here, such as transitioning to the main app interface

    def deny_2fa(self):
        # Simulate a denied 2FA result
        self.prompt_window.destroy()
        messagebox.showerror("2FA Status", "2FA Denied. Login failed.")

# Initialize the Tkinter window
root = tk.Tk()
app = CryptKeyApp(root)
root.mainloop()
