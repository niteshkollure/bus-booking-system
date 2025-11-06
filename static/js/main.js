// hero tilt
document.addEventListener('mousemove', parallaxHero);
function parallaxHero(e){
  const hero = document.querySelector('.hero-card');
  if(!hero) return;
  const rect = hero.getBoundingClientRect();
  const cx = rect.left + rect.width/2;
  const cy = rect.top + rect.height/2;
  const dx = e.clientX - cx;
  const dy = e.clientY - cy;
  const rx = (dy / rect.height) * 6;
  const ry = -(dx / rect.width) * 6;
  hero.style.transform = `rotateX(${rx}deg) rotateY(${ry}deg)`;
}

// -------- Seat map renderer and interaction --------
document.addEventListener('DOMContentLoaded', function () {
  try {
    renderSeatMap();
  } catch (err) {
    console.error("SeatMap render error:", err);
  }
});

function renderSeatMap() {
  const container = document.getElementById('seatMap');
  if (!container) {
    // Not on booking page
    return;
  }

  const booked = (window.BOOKED_SEATS || []).map(String);
  const totalSeats = Number(window.TOTAL_SEATS) || 40;
  const price = Number(window.PRICE) || 0;
  const passengerName = (window.PASSENGER_NAME || "").trim();

  // layout: 5 columns (left 2, aisle, right 2)
  const cols = 5;
  const seatsPerRow = 4;
  const rows = Math.ceil(totalSeats / seatsPerRow);

  container.innerHTML = '';
  let seatNum = 1;

  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      if (c === 2) {
        const aisle = document.createElement('div');
        aisle.className = 'seat aisle';
        container.appendChild(aisle);
        continue;
      }

      if (seatNum > totalSeats) {
        const filler = document.createElement('div');
        filler.className = 'seat aisle';
        container.appendChild(filler);
        continue;
      }

      const seat = document.createElement('div');
      seat.className = 'seat';
      seat.dataset.seat = seatNum;

      const numSpan = document.createElement('span');
      numSpan.className = 'num';
      numSpan.textContent = seatNum;
      seat.appendChild(numSpan);

      const label = document.createElement('span');
      label.className = 'seat-label';
      seat.appendChild(label);

      const pname = document.createElement('span');
      pname.className = 'passenger';
      seat.appendChild(pname);

      if (booked.includes(String(seatNum))) {
        seat.classList.add('booked');
        seat.title = 'Booked';
      }

      seat.addEventListener('click', function () {
        if (seat.classList.contains('booked')) return;
        if (seat.classList.contains('selected')) {
          seat.classList.remove('selected');
          pname.textContent = '';
        } else {
          seat.classList.add('selected');
          pname.textContent = passengerName || 'You';
        }
        updateSummary();
      });

      container.appendChild(seat);
      seatNum++;
    }
  }

  updateSummary();

  function updateSummary() {
    const selEls = Array.from(document.querySelectorAll('.seat.selected'));
    const seatNums = selEls.map(s => Number(s.dataset.seat)).sort((a,b)=>a-b);
    const count = seatNums.length;
    const totalFare = (count * price).toFixed(2);

    const selCountEl = document.getElementById('selCount');
    const selTotalEl = document.getElementById('selTotal');
    const selListEl = document.getElementById('selList');
    const hiddenInput = document.getElementById('selectedSeats');

    if (selCountEl) selCountEl.textContent = count;
    if (selTotalEl) selTotalEl.textContent = totalFare;
    if (selListEl) selListEl.textContent = seatNums.length ? seatNums.join(', ') : '—';
    if (hiddenInput) hiddenInput.value = seatNums.join(',');

    // debug
    // console.log("Updated selection:", { seatNums, totalFare });
  }
}

// track simulation
function startTrack(){
  const pnr = document.getElementById('pnrInput').value.trim();
  if(!pnr) return alert('Enter PNR to track');
  fetch(`/api/bus_location/${encodeURIComponent(pnr)}`)
    .then(r=>r.json()).then(data=>{
      document.getElementById('status').textContent = data.status || 'On Time';
      document.getElementById('nextStop').textContent = data.next_stop || '—';
      document.getElementById('eta').textContent = data.eta || '—';
      const map = document.getElementById('mapPlace');
      map.textContent = `Lat: ${data.latitude.toFixed(4)}, Lng: ${data.longitude.toFixed(4)}`;
    })
    .catch(err=> {
      document.getElementById('status').textContent = 'Offline';
      document.getElementById('nextStop').textContent = '—';
      document.getElementById('eta').textContent = '—';
    })
}
