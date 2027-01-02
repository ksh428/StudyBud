// // Actions:

// const closeButton = `<svg version="1.1" xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">
// <title>remove</title>
// <path d="M27.314 6.019l-1.333-1.333-9.98 9.981-9.981-9.981-1.333 1.333 9.981 9.981-9.981 9.98 1.333 1.333 9.981-9.98 9.98 9.98 1.333-1.333-9.98-9.98 9.98-9.981z"></path>
// </svg>
// `;
// const menuButton = `<svg version="1.1" xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">
// <title>ellipsis-horizontal</title>
// <path d="M16 7.843c-2.156 0-3.908-1.753-3.908-3.908s1.753-3.908 3.908-3.908c2.156 0 3.908 1.753 3.908 3.908s-1.753 3.908-3.908 3.908zM16 1.98c-1.077 0-1.954 0.877-1.954 1.954s0.877 1.954 1.954 1.954c1.077 0 1.954-0.877 1.954-1.954s-0.877-1.954-1.954-1.954z"></path>
// <path d="M16 19.908c-2.156 0-3.908-1.753-3.908-3.908s1.753-3.908 3.908-3.908c2.156 0 3.908 1.753 3.908 3.908s-1.753 3.908-3.908 3.908zM16 14.046c-1.077 0-1.954 0.877-1.954 1.954s0.877 1.954 1.954 1.954c1.077 0 1.954-0.877 1.954-1.954s-0.877-1.954-1.954-1.954z"></path>
// <path d="M16 31.974c-2.156 0-3.908-1.753-3.908-3.908s1.753-3.908 3.908-3.908c2.156 0 3.908 1.753 3.908 3.908s-1.753 3.908-3.908 3.908zM16 26.111c-1.077 0-1.954 0.877-1.954 1.954s0.877 1.954 1.954 1.954c1.077 0 1.954-0.877 1.954-1.954s-0.877-1.954-1.954-1.954z"></path>
// </svg>
// `;

// const actionButtons = document.querySelectorAll('.action-button');

// if (actionButtons) {
//   actionButtons.forEach(button => {
//     button.addEventListener('click', () => {
//       const buttonId = button.dataset.id;
//       let popup = document.querySelector(`.popup-${buttonId}`);
//       console.log(popup);
//       if (popup) {
//         button.innerHTML = menuButton;
//         return popup.remove();
//       }

//       const deleteUrl = button.dataset.deleteUrl;
//       const editUrl = button.dataset.editUrl;
//       button.innerHTML = closeButton;

//       popup = document.createElement('div');
//       popup.classList.add('popup');
//       popup.classList.add(`popup-${buttonId}`);
//       popup.innerHTML = `<a href="${editUrl}">Edit</a>
//       <form action="${deleteUrl}" method="delete">
//         <button type="submit">Delete</button>
//       </form>`;
//       button.insertAdjacentElement('afterend', popup);
//     });
//   });
// }

// Menu

const dropdownMenu = document.querySelector(".dropdown-menu");
const dropdownButton = document.querySelector(".dropdown-button");

if (dropdownButton) {
  dropdownButton.addEventListener("click", () => {
    dropdownMenu.classList.toggle("show");
  });
}

// Upload Image
const photoInput = document.querySelector("#avatar");
const photoPreview = document.querySelector("#preview-avatar");
if (photoInput)
  photoInput.onchange = () => {
    const [file] = photoInput.files;
    if (file) {
      photoPreview.src = URL.createObjectURL(file);
    }
  };

// Scroll to Bottom
const conversationThread = document.querySelector(".room__box");
if (conversationThread) conversationThread.scrollTop = conversationThread.scrollHeight;

async function requestRoom(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    mode: "same-origin",
    headers: { Accept: "application/json", ...options.headers }
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    const errors = Object.entries(data || {}).map(([field, message]) =>
      field === "detail" ? message : `${field}: ${message}`
    );
    throw new Error(errors.join(" ") || "Room request failed. Refresh the page and try again.");
  }
  return data;
}

function bindRoomForm(form, { url, method, successUrl }) {
  const submit = form.querySelector('[type="submit"]');
  const alert = form.querySelector('[role="alert"]');
  window.addEventListener("pageshow", () => { submit.disabled = false; });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    submit.disabled = true;
    alert.hidden = true;
    const fields = new FormData(form);
    const token = fields.get("csrfmiddlewaretoken");
    fields.delete("csrfmiddlewaretoken");
    try {
      await requestRoom(url, {
        method,
        headers: { "X-CSRFToken": token },
        body: method === "DELETE" ? undefined : fields
      });
      window.location.assign(successUrl);
    } catch (error) {
      alert.textContent = error.message;
      alert.hidden = false;
      submit.disabled = false;
    }
  });
}

function roomCard(template, room) {
  const card = template.content.cloneNode(true);
  const author = card.querySelector(".roomListRoom__author");
  if (room.host_url) author.href = room.host_url;
  if (room.avatar) author.querySelector("img").src = room.avatar;
  author.querySelector("span").textContent = room.host ? "@" + room.host.username : "Former user";
  card.querySelector(".roomListRoom__actions span").textContent = room.age;
  const title = card.querySelector(".roomListRoom__content a");
  title.href = room.page_url;
  title.textContent = room.name;
  const joined = card.querySelector(".roomListRoom__joined");
  joined.href = room.page_url;
  joined.querySelector("span").textContent = room.participant_count + " / " + room.capacity + " Joined";
  card.querySelector(".roomListRoom__topic").textContent = room.topic || "";
  return card;
}

function initFeed(feed) {
  const params = new URLSearchParams(location.search);
  const host = feed.dataset.host;
  const order = feed.querySelector("select");
  const status = feed.querySelector("#feed-status");
  const count = document.getElementById("room-count");
  const previous = feed.querySelector("#prev-page");
  const next = feed.querySelector("#next-page");
  let page = Number(params.get("page")) || 1;
  let pending;

  async function load(number) {
    pending?.abort();
    pending = new AbortController();
    const query = new URLSearchParams({ page: number, ordering: order.value });
    if (host) query.set("host", host);
    for (const key of ["topic", "q"]) {
      if (!host && params.get(key)) query.set(key, params.get(key));
    }
    status.textContent = "Loading rooms...";
    try {
      const data = await requestRoom(feed.dataset.url + "?" + query, { signal: pending.signal });
      const template = feed.querySelector("template");
      feed.querySelector("#room-cards").replaceChildren(...data.results.map(room => roomCard(template, room)));
      if (count) count.textContent = data.count + " rooms available";
      status.textContent = data.count ? "" : "No matching rooms.";
      page = number;
      previous.disabled = !data.previous;
      next.disabled = !data.next;
      feed.querySelector("nav").hidden = !data.previous && !data.next;
      feed.querySelector("#page-number").textContent = "Page " + page;
      query.delete("host");
      history.replaceState(null, "", "?" + query);
    } catch (error) {
      if (error.name === "AbortError") return;
      if (count) count.textContent = "";
      status.textContent = error.message;
    }
  }

  previous.onclick = () => load(page - 1);
  next.onclick = () => load(page + 1);
  order.value = params.get("ordering") || "-updated";
  if (!order.value) order.value = "-updated";
  order.onchange = () => load(1);
  if (!host) {
    const inputs = document.querySelectorAll('.header__search input[name="q"]');
    for (const input of inputs) {
      input.value = params.get("q") || "";
      input.form.onsubmit = event => {
        event.preventDefault();
        params.set("q", input.value.trim());
        inputs.forEach(other => other.value = input.value);
        load(1);
      };
    }
  }
  load(page);
}

async function loadTopics(target) {
  const params = new URLSearchParams(location.search);
  const preview = target.hasAttribute("data-preview");
  const suggestions = target.tagName === "DATALIST";
  const url = new URL(target.dataset.topics, location.origin);
  if (!preview && !suggestions) {
    const input = document.querySelector(".topics-page input");
    input.value = params.get("q") || "";
    url.searchParams.set("q", input.value);
  }
  try {
    const topics = await requestRoom(url);
    if (suggestions) {
      target.replaceChildren(...topics.map(topic => new Option(topic.name, topic.name)));
      return;
    }
    const selected = params.get("topic");
    target.replaceChildren();
    function item(name, id, count) {
      const li = document.createElement("li");
      const link = document.createElement("a");
      link.href = target.dataset.home + (id ? "?topic=" + id : "");
      link.textContent = name;
      if (selected === id) link.className = "active";
      if (count !== undefined) {
        const badge = document.createElement("span");
        badge.textContent = count;
        link.append(badge);
      }
      li.append(link);
      target.append(li);
    }
    item("All rooms", null);
    for (const [index, topic] of topics.entries()) {
      if (preview && index >= 4 && String(topic.id) !== selected) continue;
      item(topic.name, String(topic.id), topic.room_count);
    }
    if (!topics.length) target.append("No matching topics.");
  } catch (error) {
    if (!suggestions) target.textContent = error.message;
  }
}

const feed = document.getElementById("room-feed");
if (feed) initFeed(feed);
document.querySelectorAll("[data-topics]").forEach(loadTopics);
