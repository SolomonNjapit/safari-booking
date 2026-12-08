const API = "https://safari-booking-ftwe.onrender.com";

const form = document.getElementById("booking-form");
const statusEl = document.getElementById("form-status");

function setStatus(message, isError = false) {
  statusEl.textContent = message;
  statusEl.style.color = isError ? "#b00020" : "#1b5e20";
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = src;
    script.onload = resolve;
    script.onerror = reject;
    document.head.appendChild(script);
  });
}

// Never let the form send a booking without a paid deposit.
form.addEventListener(
  "submit",
  (event) => {
    event.preventDefault();
    event.stopImmediatePropagation();
  },
  true
);

async function initPayPal() {
  try {
    const config = await (await fetch(`${API}/api/config`)).json();
    await loadScript(
      `https://www.paypal.com/sdk/js?client-id=${config.client_id}&currency=USD&intent=capture`
    );
  } catch (error) {
    setStatus("Payment is unavailable right now. Please try again later.", true);
    return;
  }

  paypal
    .Buttons({
      onClick: (data, actions) => {
        if (!form.reportValidity()) {
          return actions.reject();
        }
        setStatus("");
      },

      createOrder: async () => {
        const response = await fetch(`${API}/api/create-order`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ package: form.elements["package"].value }),
        });
        const order = await response.json();
        if (!order.id) {
          setStatus("Could not start the payment. Please try again.", true);
          throw new Error("Order was not created");
        }
        return order.id;
      },

      onApprove: async (data) => {
        const response = await fetch(`${API}/api/capture-order/${data.orderID}`, {
          method: "POST",
        });
        const result = await response.json();

        if (result.status !== "COMPLETED") {
          setStatus("Payment was not completed. You have not been charged.", true);
          return;
        }

        // Payment succeeded, so send the booking details to Formspree.
        const bookingData = new FormData(form);
        bookingData.append("paypal_order_id", data.orderID);
        bookingData.append("deposit_status", "PAID");

        await fetch(form.action, {
          method: "POST",
          body: bookingData,
          headers: { Accept: "application/json" },
        });

        setStatus("Deposit received. Thank you! We will contact you shortly.");
        form.reset();
      },

      onCancel: () => setStatus("Payment cancelled.", true),
      onError: () => setStatus("Something went wrong with the payment.", true),
    })
    .render("#paypal-button-container");
}

initPayPal();