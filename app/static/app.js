document.getElementById("item-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("item-input");
  const msg = document.getElementById("message");
  const res = await fetch("/api/items", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: input.value }),
  });
  const body = await res.json();
  if (res.ok) {
    const li = document.createElement("li");
    li.dataset.id = body.id;
    li.textContent = body.name; // textContent avoids XSS
    document.getElementById("item-list").appendChild(li);
    msg.textContent = "Added: " + body.name;
    input.value = "";
  } else {
    msg.textContent = "Error: " + body.error;
  }
});
