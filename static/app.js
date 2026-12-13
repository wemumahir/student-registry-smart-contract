// Interface : supporte le mode Serveur (Flask + Web3.py / Ganache)
// et le mode Navigateur (MetaMask + Polygon Amoy Testnet ou Ganache).

const form = document.getElementById("studentForm");
const submitBtn = document.getElementById("submitBtn");
const txResult = document.getElementById("txResult");
const rows = document.getElementById("studentRows");
const count = document.getElementById("studentCount");

const connectWalletBtn = document.getElementById("connectWalletBtn");
const switchAmoyBtn = document.getElementById("switchAmoyBtn");
const serverModeBtn = document.getElementById("serverModeBtn");
const contractRow = document.getElementById("contractRow");
const contractAddressInput = document.getElementById("contractAddressInput");
const applyContractBtn = document.getElementById("applyContractBtn");
const statusMode = document.getElementById("statusMode");

const POLYGON_AMOY_CHAIN_ID = 80002;
const DEFAULT_AMOY = {
  chain_id: POLYGON_AMOY_CHAIN_ID,
  chain_id_hex: "0x13882",
  name: "Polygon Amoy Testnet",
  rpc_url: "https://rpc-amoy.polygon.technology",
  explorer_url: "https://amoy.polygonscan.com",
  currency: { name: "POL", symbol: "POL", decimals: 18 },
};

const state = {
  mode: "server", // "server" | "metamask"
  config: null,
  mmProvider: null,
  mmAccount: null,
  mmChainId: null,
  mmListenersAttached: false,
};

const shortHex = (value) => (value ? `${value.slice(0, 8)}…${value.slice(-6)}` : "–");

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `Erreur HTTP ${res.status}`);
  return data;
}

async function ensureConfig() {
  if (!state.config) {
    state.config = await api("/api/config");
  }
  return state.config;
}

function networkLabel(chainId) {
  if (chainId === 80002) return "Polygon Amoy (80002)";
  if (chainId === 1337) return "Ganache (1337)";
  if (chainId === 31337) return "Hardhat (31337)";
  return chainId != null ? `${chainId}` : "–";
}

function getSavedContractAddress(chainId) {
  const stored = localStorage.getItem(`student_registry_contract_${chainId}`);
  if (stored) return stored;
  if (chainId === POLYGON_AMOY_CHAIN_ID) {
    return state.config?.networks?.polygon_amoy?.contract_address || "";
  }
  return state.config?.contract_address || "";
}

function setSavedContractAddress(chainId, address) {
  if (address) {
    localStorage.setItem(`student_registry_contract_${chainId}`, address);
  } else {
    localStorage.removeItem(`student_registry_contract_${chainId}`);
  }
}

function activeContractAddress() {
  const manual = contractAddressInput.value.trim();
  if (manual) return manual;
  return getSavedContractAddress(state.mmChainId);
}

function cell(text) {
  const td = document.createElement("td");
  td.textContent = text;
  return td;
}

function showResult(ok, lines) {
  txResult.hidden = false;
  txResult.className = `tx-result ${ok ? "ok" : "err"}`;
  txResult.replaceChildren(...lines.map((line) => {
    const div = document.createElement("div");
    if (Array.isArray(line)) {
      div.append(line[0]);
      const code = document.createElement("code");
      code.textContent = line[1];
      div.append(code);
    } else if (line && typeof line === "object" && line.href) {
      const a = document.createElement("a");
      a.href = line.href;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.className = "tx-link";
      a.textContent = line.label;
      div.append(a);
    } else {
      div.textContent = line;
    }
    return div;
  }));
}

function updateWalletUi() {
  const isMM = state.mode === "metamask";
  statusMode.textContent = isMM ? "MetaMask" : "Serveur";
  serverModeBtn.hidden = !isMM;
  contractRow.hidden = !isMM;
  connectWalletBtn.textContent = isMM && state.mmAccount
    ? `MetaMask : ${shortHex(state.mmAccount)}`
    : "Connecter MetaMask";
}

async function getBrowserContract(withSigner = false) {
  const cfg = await ensureConfig();
  const addr = activeContractAddress();
  if (!addr || !window.ethers.isAddress(addr)) {
    throw new Error("Adresse de contrat invalide ou manquante. Collez l'adresse déployée ci-dessus.");
  }
  const runner = withSigner ? await state.mmProvider.getSigner() : state.mmProvider;
  return new window.ethers.Contract(addr, cfg.abi, runner);
}

async function loadStatus() {
  const pill = document.getElementById("statusConnection");
  try {
    if (state.mode === "metamask") {
      const net = await state.mmProvider.getNetwork();
      state.mmChainId = Number(net.chainId);
      const block = await state.mmProvider.getBlockNumber();
      const addr = activeContractAddress();
      let deployed = false;
      if (addr && window.ethers.isAddress(addr)) {
        const code = await state.mmProvider.getCode(addr);
        deployed = code && code !== "0x";
      }
      pill.textContent = deployed
        ? "Connecté (MetaMask)"
        : "Contrat introuvable sur ce réseau";
      pill.className = `pill ${deployed ? "ok" : "err"}`;
      document.getElementById("statusChain").textContent = networkLabel(state.mmChainId);
      document.getElementById("statusBlock").textContent = `#${block}`;
      const contract = document.getElementById("statusContract");
      contract.textContent = shortHex(addr);
      contract.title = addr || "";
      const account = document.getElementById("statusAccount");
      account.textContent = shortHex(state.mmAccount);
      account.title = state.mmAccount || "";
      return;
    }

    const s = await api("/api/status");
    pill.textContent = s.connected ? (s.contract_deployed ? "Connecté" : "Contrat introuvable") : "Hors ligne";
    pill.className = `pill ${s.connected && s.contract_deployed ? "ok" : "err"}`;
    document.getElementById("statusChain").textContent = networkLabel(s.chain_id);
    document.getElementById("statusBlock").textContent = s.block_number != null ? `#${s.block_number}` : "–";
    const contract = document.getElementById("statusContract");
    contract.textContent = shortHex(s.contract_address);
    contract.title = s.contract_address || "";
    const account = document.getElementById("statusAccount");
    account.textContent = shortHex(s.account);
    account.title = s.account || "";
  } catch (err) {
    pill.textContent = err.message;
    pill.className = "pill err";
  }
}

async function loadStudents() {
  try {
    let students;
    if (state.mode === "metamask") {
      const contract = await getBrowserContract(false);
      const raw = await contract.getStudents();
      students = raw.map((row, i) => ({
        id: i + 1,
        nom: row.nom ?? row[0],
        prenom: row.prenom ?? row[1],
      }));
    } else {
      students = await api("/api/students");
    }

    count.textContent = students.length;
    rows.replaceChildren();
    if (students.length === 0) {
      const tr = document.createElement("tr");
      const td = cell("Aucun étudiant enregistré pour le moment.");
      td.colSpan = 3;
      td.className = "empty";
      tr.append(td);
      rows.append(tr);
      return;
    }
    for (const s of students) {
      const tr = document.createElement("tr");
      tr.append(cell(s.id), cell(s.nom), cell(s.prenom));
      rows.append(tr);
    }
  } catch (err) {
    count.textContent = "0";
    rows.innerHTML = "";
    const tr = document.createElement("tr");
    const td = cell(err.message);
    td.colSpan = 3;
    td.className = "empty";
    tr.append(td);
    rows.append(tr);
  }
}

async function syncMetaMaskState() {
  state.mmProvider = new window.ethers.BrowserProvider(window.ethereum);
  const net = await state.mmProvider.getNetwork();
  state.mmChainId = Number(net.chainId);
  const saved = getSavedContractAddress(state.mmChainId);
  contractAddressInput.value = saved;
  updateWalletUi();
  await Promise.all([loadStatus(), loadStudents()]);
}

async function connectMetaMask() {
  if (!window.ethereum) {
    showResult(false, [
      "MetaMask n'est pas détecté dans ce navigateur.",
      { href: "https://metamask.io/download/", label: "Installer MetaMask" },
    ]);
    return;
  }
  if (!window.ethers) {
    showResult(false, ["Bibliothèque ethers.js indisponible (vérifiez la connexion Internet)."]);
    return;
  }

  await ensureConfig();
  const accounts = await window.ethereum.request({ method: "eth_requestAccounts" });
  if (!accounts || accounts.length === 0) {
    throw new Error("Aucun compte MetaMask sélectionné.");
  }

  state.mode = "metamask";
  state.mmAccount = window.ethers.getAddress(accounts[0]);

  if (!state.mmListenersAttached) {
    window.ethereum.on("accountsChanged", async (accs) => {
      if (!accs || accs.length === 0) {
        switchToServerMode();
        return;
      }
      state.mmAccount = window.ethers.getAddress(accs[0]);
      if (state.mode === "metamask") {
        await syncMetaMaskState();
      }
    });
    window.ethereum.on("chainChanged", async () => {
      if (state.mode === "metamask") {
        await syncMetaMaskState();
      }
    });
    state.mmListenersAttached = true;
  }

  await syncMetaMaskState();
}

async function switchToPolygonAmoy() {
  if (state.mode !== "metamask") {
    await connectMetaMask();
  }
  const cfg = await ensureConfig();
  const amoy = cfg.networks?.polygon_amoy || DEFAULT_AMOY;

  try {
    await window.ethereum.request({
      method: "wallet_switchEthereumChain",
      params: [{ chainId: amoy.chain_id_hex }],
    });
  } catch (err) {
    if (err.code === 4902) {
      await window.ethereum.request({
        method: "wallet_addEthereumChain",
        params: [{
          chainId: amoy.chain_id_hex,
          chainName: amoy.name,
          nativeCurrency: amoy.currency,
          rpcUrls: [amoy.rpc_url],
          blockExplorerUrls: [amoy.explorer_url],
        }],
      });
    } else {
      throw err;
    }
  }
  await syncMetaMaskState();
}

function switchToServerMode() {
  state.mode = "server";
  txResult.hidden = true;
  updateWalletUi();
  loadStatus();
  loadStudents();
}

connectWalletBtn.addEventListener("click", async () => {
  try {
    await connectMetaMask();
  } catch (err) {
    showResult(false, [err.message || "Connexion MetaMask annulée."]);
  }
});

switchAmoyBtn.addEventListener("click", async () => {
  try {
    await switchToPolygonAmoy();
  } catch (err) {
    showResult(false, [err.message || "Impossible de basculer vers Polygon Amoy."]);
  }
});

serverModeBtn.addEventListener("click", switchToServerMode);

applyContractBtn.addEventListener("click", async () => {
  const addr = contractAddressInput.value.trim();
  if (addr && (!window.ethers || !window.ethers.isAddress(addr))) {
    showResult(false, ["Adresse Ethereum invalide (doit commencer par 0x et contenir 42 caractères)."]);
    return;
  }
  setSavedContractAddress(state.mmChainId, addr);
  txResult.hidden = true;
  await Promise.all([loadStatus(), loadStudents()]);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const nom = form.nom.value.trim();
  const prenom = form.prenom.value.trim();
  submitBtn.disabled = true;
  submitBtn.textContent = state.mode === "metamask"
    ? "Confirmation dans MetaMask…"
    : "Transaction en cours…";

  try {
    if (state.mode === "metamask") {
      if (!nom || !prenom) throw new Error("Nom et prénom obligatoires.");
      if (nom.length > 64 || prenom.length > 64) {
        throw new Error("Nom ou prénom dépasse 64 caractères.");
      }
      const contract = await getBrowserContract(true);
      const tx = await contract.addStudent(nom, prenom);
      submitBtn.textContent = "Validation sur la blockchain…";
      showResult(true, [
        "Transaction envoyée, attente de confirmation…",
        ["Hash : ", tx.hash],
      ]);
      const receipt = await tx.wait();
      const lines = [
        `${prenom} ${nom} enregistré(e) dans le bloc #${receipt.blockNumber} (via MetaMask).`,
        ["Transaction : ", receipt.hash],
      ];
      if (state.mmChainId === POLYGON_AMOY_CHAIN_ID) {
        const explorer = state.config?.networks?.polygon_amoy?.explorer_url || DEFAULT_AMOY.explorer_url;
        lines.push({ href: `${explorer}/tx/${receipt.hash}`, label: "Voir sur PolygonScan Amoy ↗" });
      }
      showResult(true, lines);
    } else {
      const tx = await api("/api/students", {
        method: "POST",
        body: JSON.stringify({ nom, prenom }),
      });
      showResult(true, [
        `${tx.prenom} ${tx.nom} enregistré(e) dans le bloc #${tx.block_number}.`,
        ["Transaction : ", tx.tx_hash],
      ]);
    }

    form.reset();
    form.nom.focus();
    await Promise.all([loadStudents(), loadStatus()]);
  } catch (err) {
    showResult(false, [err?.shortMessage || err?.message || "Erreur lors de la transaction."]);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Enregistrer sur la blockchain";
  }
});

document.getElementById("refreshBtn").addEventListener("click", () => {
  loadStudents();
  loadStatus();
});

updateWalletUi();
ensureConfig().catch(() => null).finally(() => {
  loadStatus();
  loadStudents();
});
