// @ts-nocheck
import { useState, useRef, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth, API } from "../App";
import axios from "axios";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { Textarea } from "../components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "../components/ui/select";
import { Switch } from "../components/ui/switch";
import { Badge } from "../components/ui/badge";
import { toast } from "sonner";
import SignaturePad from "../components/SignaturePad";
import BarcodeScanner from "../components/BarcodeScanner";
import { useTimer } from "../hooks/useTimer";
import { saveOfflineWO, getOfflineWOs, clearOfflineWO } from "../utils/offlineDB";

// ── Constants ──────────────────────────────────────────────────────────────
const STEPS = ["industry", "capture", "readings", "structure", "review", "sign", "export"];
const STEP_LABELS = ["Industry", "Capture", "Readings", "Structure", "Review", "Sign", "Complete"];

const INDUSTRIES = [
  { key: "biomedical",   label: "Biomedical / Healthcare",       icon: "🏥", standard: "AS/NZS 3551" },
  { key: "test_and_tag", label: "Test & Tag / Electrical Safety", icon: "🔌", standard: "AS/NZS 3760" },
  { key: "hvac",         label: "HVAC / Refrigeration",           icon: "❄️", standard: "AS/NZS 3000" },
  { key: "plumbing",     label: "Plumbing / Gas",                 icon: "🔧", standard: "AS/NZS 3500" },
  { key: "electrical",   label: "Electrical / Switchboard",       icon: "⚡", standard: "AS/NZS 3000" },
];

const DEVICE_TYPES_3760 = [
  { key: "class1",               label: "Class 1 Appliance",          desc: "Earthed — kettles, heaters, toasters" },
  { key: "class2",               label: "Class 2 Appliance",          desc: "Double-insulated — drills, IT equipment" },
  { key: "extension_lead",       label: "Extension Lead / IEC Lead",   desc: "Extension leads, IEC clover leads" },
  { key: "epod",                 label: "EPOD / Power Board",          desc: "Power boards and EPODs" },
  { key: "lead_surge",           label: "Lead Class - Surge (MOV)",    desc: "Surge protected equipment" },
  { key: "portable_rcd_switch",  label: "Portable RCD (Switch Type)",  desc: "Power latching switch type" },
  { key: "portable_rcd_epod",    label: "Portable RCD (EPOD Type)",    desc: "EPOD type RCD" },
];

const DEVICE_TYPES_3551 = [
  { key: "class1_biomedical", label: "Class 1 Biomedical", desc: "Earthed medical equipment" },
];

// Test schemas keyed by device_type
const TEST_SCHEMAS = {
  class1: [
    { key: "visual_inspection", label: "Visual Inspection",                unit: "pass/fail", limit: null },
    { key: "earth_continuity",  label: "Earth Continuity (Ω)",             unit: "Ω",        limit: "<1Ω" },
    { key: "insulation_500v",   label: "Insulation Resistance 500V DC",    unit: "MΩ",       limit: ">1MΩ" },
    { key: "leakage_current",   label: "Current Leakage 230V",             unit: "mA",       limit: "<5mA" },
    { key: "polarity",          label: "Polarity",                          unit: "pass/fail", limit: null },
  ],
  class2: [
    { key: "visual_inspection", label: "Visual Inspection",                unit: "pass/fail", limit: null },
    { key: "insulation_500v",   label: "Insulation Resistance 500V DC",    unit: "MΩ",       limit: ">1MΩ" },
    { key: "leakage_current",   label: "Current Leakage 230V",             unit: "mA",       limit: "<1mA" },
  ],
  extension_lead: [
    { key: "visual_inspection", label: "Visual Inspection",                unit: "pass/fail", limit: null },
    { key: "earth_continuity",  label: "Earth Continuity (Ω)",             unit: "Ω",        limit: "<1Ω" },
    { key: "insulation_500v",   label: "Insulation Resistance 500V DC",    unit: "MΩ",       limit: ">1MΩ" },
    { key: "polarity",          label: "Polarity",                          unit: "pass/fail", limit: null },
  ],
  epod: [
    { key: "visual_inspection", label: "Visual Inspection",                unit: "pass/fail", limit: null },
    { key: "earth_continuity",  label: "Earth Continuity (Ω)",             unit: "Ω",        limit: "<1Ω" },
    { key: "insulation_500v",   label: "Insulation Resistance 500V DC",    unit: "MΩ",       limit: ">1MΩ" },
    { key: "polarity",          label: "Polarity",                          unit: "pass/fail", limit: null },
  ],
  lead_surge: [
    { key: "visual_inspection", label: "Visual Inspection",                unit: "pass/fail", limit: null },
    { key: "earth_continuity",  label: "Earth Continuity (Ω)",             unit: "Ω",        limit: "<1Ω" },
    { key: "insulation_250v",   label: "Insulation Resistance 250V DC",    unit: "MΩ",       limit: ">1MΩ" },
    { key: "polarity",          label: "Polarity",                          unit: "pass/fail", limit: null },
  ],
  portable_rcd_switch: [
    { key: "visual_inspection", label: "Visual Inspection",                unit: "pass/fail", limit: null },
    { key: "earth_continuity",  label: "Earth Continuity (Ω)",             unit: "Ω",        limit: "<1Ω" },
    { key: "leakage_current",   label: "Current Leakage 230V",             unit: "mA",       limit: "<1mA" },
    { key: "trip_time_0deg",    label: "Trip Time 0°",                     unit: "ms",       limit: "Record highest" },
    { key: "trip_time_180deg",  label: "Trip Time 180°",                   unit: "ms",       limit: "Record highest" },
    { key: "push_button_test",  label: "Push Button Test",                 unit: "pass/fail", limit: null },
  ],
  portable_rcd_epod: [
    { key: "visual_inspection", label: "Visual Inspection",                unit: "pass/fail", limit: null },
    { key: "earth_continuity",  label: "Earth Continuity (Ω)",             unit: "Ω",        limit: "<1Ω" },
    { key: "insulation_500v",   label: "Insulation Resistance 500V DC",    unit: "MΩ",       limit: ">1MΩ" },
    { key: "polarity",          label: "Polarity",                          unit: "pass/fail", limit: null },
    { key: "trip_time_0deg",    label: "Trip Time 0°",                     unit: "ms",       limit: "Record highest" },
    { key: "trip_time_180deg",  label: "Trip Time 180°",                   unit: "ms",       limit: "Record highest" },
    { key: "push_button_test",  label: "Push Button Test",                 unit: "pass/fail", limit: null },
  ],
  class1_biomedical: [
    { key: "zero_m",                label: "Earth Continuity ZERO-M",        unit: "Ω",   limit: "<0.1Ω" },
    { key: "pere",                  label: "Protective Earth Resistance",     unit: "Ω",   limit: "<0.2Ω" },
    { key: "insm_pe",               label: "Insulation Resistance",           unit: "MΩ",  limit: ">2MΩ" },
    { key: "le_open_acdc_pnnc",     label: "Leakage NC Normal",              unit: "µA",  limit: "<500µA" },
    { key: "lenc_open_acdc_pnecnc", label: "Enclosure Leakage NC",           unit: "µA",  limit: "<100µA" },
    { key: "lenc_open_acdc_pneonc", label: "Enclosure Leakage Open NC",      unit: "µA",  limit: "<500µA" },
    { key: "le_open_acdc_pnno",     label: "Leakage NO Normal",              unit: "µA",  limit: "<1000µA" },
    { key: "lenc_open_acdc_pnecno", label: "Enclosure Leakage NO",           unit: "µA",  limit: "<500µA" },
    { key: "volts_ln",              label: "Supply Voltage L-N",             unit: "V",   limit: null },
    { key: "visual_inspection",     label: "Visual Inspection",              unit: "pass/fail", limit: null },
  ],
};

const DEMO_READINGS = {
  biomedical:   { zero_m: "0.000", pere: "0.103", insm_pe: "999", le_open_acdc_pnnc: "161.3", le_open_acdc_pnno: "296" },
  test_and_tag: { earth_continuity: "0.05", insulation_500v: "7200", leakage_current: "0.02", polarity: "pass" },
  hvac:         { supply_air_temp: "12.5°C", return_air_temp: "22.0°C", static_pressure: "150Pa", refrigerant_charge: "OK", electrical_check: "pass" },
  plumbing:     { pressure_test: "600kPa", flow_rate: "18L/min", temperature: "60°C", visual_inspection: "pass" },
  electrical:   { insulation_resistance: ">1000MΩ", earth_fault_loop: "0.4Ω", rcd_trip_time: "18ms", visual_inspection: "pass" },
};

const initialFormData = {
  wo_id: "", serial_number: "", asset_id: "", model: "", manufacturer: "",
  location: "", problem_description: "", work_performed: "", parts_used: [],
  risk_level: "Low", technician_notes: "", readings: {}, photo_ids: [],
  voice_note_id: null, gps_lat: null, gps_lng: null,
  industry: null, standard: null, device_type: null,
  test_readings: {}, overall_result: null, offline_id: null,
  compliance: {
    electrical_safety: false, performance_verification: false, calibration: false,
    visual_inspection: false, parts_traceability: false, risk_assessment: false, documentation: false,
  },
};

// ── Helpers ────────────────────────────────────────────────────────────────
const genOfflineId = () => `offline-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

const isPassFail = (unit) => unit === "pass/fail";

export default function NewWorkOrderPage() {
  const navigate = useNavigate();
  const { token, user } = useAuth();
  const fileInputRef  = useRef(null);
  const photoInputRef = useRef(null);
  const timer = useTimer(API, token);

  const [step,         setStep]         = useState(0);
  const [formData,     setFormData]     = useState({ ...initialFormData, offline_id: genOfflineId() });
  const [scanning,     setScanning]     = useState(false);
  const [showScanner,  setShowScanner]  = useState(false);
  const [ocrResult,    setOcrResult]    = useState(null);
  const [suggestions,  setSuggestions]  = useState([]);
  const [submitting,   setSubmitting]   = useState(false);
  const [createdWO,    setCreatedWO]    = useState(null);
  const [partsInput,   setPartsInput]   = useState("");
  const [photos,       setPhotos]       = useState([]);
  const [assetHistory, setAssetHistory] = useState(null);
  const [isOnline,     setIsOnline]     = useState(navigator.onLine);
  const [syncing,      setSyncing]      = useState(false);
  const [pendingCount, setPendingCount] = useState(0);
  const [demoMode,     setDemoMode]     = useState(false);

  // Signature
  const [signatureData,   setSignatureData]   = useState(null);
  const [customerName,    setCustomerName]    = useState("");
  const [customerEmail,   setCustomerEmail]   = useState("");
  const [sendEmail,       setSendEmail]       = useState(false);
  const [preparingEmail,  setPreparingEmail]  = useState(false);

  // GPS
  const [gpsStatus, setGpsStatus] = useState("idle");

  // ── Online/offline monitoring ─────────────────────────────────────────────
  useEffect(() => {
    const onOnline  = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    window.addEventListener("online",  onOnline);
    window.addEventListener("offline", onOffline);
    return () => { window.removeEventListener("online", onOnline); window.removeEventListener("offline", onOffline); };
  }, []);

  useEffect(() => {
    getOfflineWOs().then((wos) => setPendingCount(wos.length)).catch(() => {});
  }, []);

  // ── Timer ─────────────────────────────────────────────────────────────────
  useEffect(() => {
    timer.start();
    return () => timer.reset();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Auto-save draft to IndexedDB on key field changes ─────────────────────
  useEffect(() => {
    if (formData.wo_id || formData.serial_number) {
      saveOfflineWO({ ...formData, _draft: true, _savedAt: new Date().toISOString() }).catch(() => {});
    }
  }, [formData.wo_id, formData.serial_number, formData.device_type, step]);

  // ── GPS ───────────────────────────────────────────────────────────────────
  const captureGPS = () => {
    if (!navigator.geolocation) { toast.error("Geolocation not supported"); return; }
    setGpsStatus("fetching");
    navigator.geolocation.getCurrentPosition(
      (pos) => { updateForm("gps_lat", pos.coords.latitude); updateForm("gps_lng", pos.coords.longitude); setGpsStatus("ok"); toast.success("Location captured"); },
      () => { setGpsStatus("error"); toast.error("Could not get location"); },
      { timeout: 10000, maximumAge: 60000 },
    );
  };

  // ── Form helpers ──────────────────────────────────────────────────────────
  const updateForm = (field, value) => setFormData((p) => ({ ...p, [field]: value }));
  const updateCompliance = (field, value) => setFormData((p) => ({ ...p, compliance: { ...p.compliance, [field]: value } }));
  const updateReading = (key, value) => setFormData((p) => ({ ...p, test_readings: { ...p.test_readings, [key]: value } }));

  // ── Industry / device selection ───────────────────────────────────────────
  const selectIndustry = (key) => {
    const ind = INDUSTRIES.find((i) => i.key === key);
    updateForm("industry", key);
    updateForm("standard", ind?.standard || null);
    updateForm("device_type", null);
    updateForm("test_readings", {});
    if (key === "biomedical") updateForm("device_type", "class1_biomedical");
  };

  const selectDeviceType = (key) => {
    updateForm("device_type", key);
    updateForm("test_readings", {});
  };

  const loadDemo = () => {
    const readings = DEMO_READINGS[formData.industry] || {};
    setFormData((p) => ({ ...p, test_readings: readings, wo_id: p.wo_id || "DEMO-001", serial_number: p.serial_number || "SN-DEMO" }));
    setDemoMode(true);
    toast.success("Demo data loaded");
  };

  // ── Voice narration via native API ────────────────────────────────────────
  const startVoiceNarration = () => {
    const text = [
      formData.wo_id && `Work order ${formData.wo_id}.`,
      formData.serial_number && `Serial number ${formData.serial_number}.`,
      formData.model && `Device model ${formData.model}.`,
      formData.device_type && `Device type ${formData.device_type.replace(/_/g, " ")}.`,
      formData.problem_description && `Problem: ${formData.problem_description}.`,
      formData.overall_result && `Overall result: ${formData.overall_result}.`,
    ].filter(Boolean).join(" ");

    if (!text) { toast.info("Fill in some fields first"); return; }

    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utt = new SpeechSynthesisUtterance(text);
      utt.lang = "en-AU";
      utt.rate = 0.95;
      window.speechSynthesis.speak(utt);
      toast.success("🔊 Reading summary aloud");
    } else {
      toast.error("Speech not supported on this device");
    }
  };

  // ── Barcode / OCR ─────────────────────────────────────────────────────────
  const onBarcodeDetected = async (raw) => {
    setShowScanner(false);
    const trimmed = raw.trim();
    setFormData((p) => ({ ...p, serial_number: p.serial_number || trimmed }));
    toast.success("🔍 Barcode detected — serial number auto-filled");
    fetchAssetHistory(trimmed);
  };

  const handleImageCapture = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setScanning(true);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const { data } = await axios.post(`${API}/ocr/scan`, fd, {
        headers: { Authorization: `Bearer ${token}`, "Content-Type": "multipart/form-data" },
      });
      setOcrResult(data);
      const x = data.extracted_fields || {};
      const hasBarcodes = data.barcodes?.length > 0;
      const hasFields   = Object.keys(x).length > 0;
      const rawBarcode     = hasBarcodes ? data.barcodes[0].data : null;
      const fallbackSerial = !hasFields && rawBarcode ? rawBarcode : null;
      setFormData((p) => ({
        ...p,
        wo_id:         x.wo_id         || p.wo_id,
        serial_number: x.serial_number || fallbackSerial || p.serial_number,
        asset_id:      x.asset_id      || p.asset_id,
        model:         x.model         || p.model,
        manufacturer:  x.manufacturer  || p.manufacturer,
      }));
      if (hasBarcodes && hasFields) toast.success(`🔍 Barcode decoded — ${Object.keys(x).length} field(s) auto-filled`);
      else if (hasBarcodes && fallbackSerial) toast.success("🔍 Barcode decoded — serial number auto-filled");
      else if (hasFields) toast.success("📋 Fields extracted from image");
      else toast.info("No data found — fill in manually");
    } catch { toast.error("Scan failed — fill in manually"); }
    finally { setScanning(false); e.target.value = ""; }
  };

  // ── Photo ─────────────────────────────────────────────────────────────────
  const uploadPhotoFile = async (file, woId) => {
    const fd = new FormData();
    fd.append("file", file);
    const { data } = await axios.post(`${API}/workorders/${woId}/photos`, fd, {
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "multipart/form-data" },
    });
    return data.photo_id;
  };

  const handlePhotoUpload = async (e) => {
    const files = Array.from(e.target.files || []);
    if (!files.length) return;
    for (const file of files) {
      const preview = URL.createObjectURL(file);
      const tempId = `temp-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      setPhotos((p) => [...p, { id: tempId, preview, uploading: true }]);
      if (createdWO) {
        try {
          const photoId = await uploadPhotoFile(file, createdWO.id);
          setPhotos((p) => p.map((ph) => ph.id === tempId ? { ...ph, id: photoId, uploading: false } : ph));
          setFormData((p) => ({ ...p, photo_ids: [...p.photo_ids, photoId] }));
        } catch { toast.error(`Photo upload failed: ${file.name}`); setPhotos((p) => p.filter((ph) => ph.id !== tempId)); }
      } else {
        setPhotos((p) => p.map((ph) => ph.id === tempId ? { ...ph, file, uploading: false } : ph));
      }
    }
    e.target.value = "";
  };

  const removePhoto = (id) => setPhotos((p) => p.filter((ph) => ph.id !== id));

  const uploadQueuedPhotos = async (woId) => {
    const queued = photos.filter((p) => p.file);
    const ids = [];
    for (const ph of queued) {
      try { ids.push(await uploadPhotoFile(ph.file, woId)); } catch (err) { console.warn("Photo upload failed", err); }
    }
    return ids;
  };

  // ── Asset history ─────────────────────────────────────────────────────────
  const fetchAssetHistory = useCallback(async (serial) => {
    if (!serial || serial.length < 4 || !isOnline) return;
    try {
      const { data } = await axios.get(`${API}/assets/${serial}/history`, { headers: { Authorization: `Bearer ${token}` } });
      if (data.total_services > 0) setAssetHistory(data);
    } catch { /* silent */ }
  }, [token, isOnline]);

  // ── Smart fill ────────────────────────────────────────────────────────────
  const fetchSuggestions = async () => {
    if (!formData.serial_number || !isOnline) return;
    try {
      const { data } = await axios.post(`${API}/smartfill/suggest`, formData, { headers: { Authorization: `Bearer ${token}` } });
      setSuggestions(data);
    } catch { /* silent */ }
  };

  const applySuggestion = (s) => {
    if (s.field === "parts_used") {
      const parts = s.value.split(" ").filter((p) => p.trim());
      updateForm("parts_used", [...new Set([...formData.parts_used, ...parts])]);
    } else { updateForm(s.field, s.value); }
    toast.success(`Applied: ${s.field}`);
  };

  // ── Parts ─────────────────────────────────────────────────────────────────
  const addPart = () => { if (partsInput.trim()) { updateForm("parts_used", [...formData.parts_used, partsInput.trim()]); setPartsInput(""); } };
  const removePart = (i) => updateForm("parts_used", formData.parts_used.filter((_, idx) => idx !== i));

  // ── Overall result ────────────────────────────────────────────────────────
  const computeOverallResult = () => {
    const schema = TEST_SCHEMAS[formData.device_type] || [];
    const required = schema.filter((t) => t.unit !== "pass/fail");
    // If any required numeric field is empty, can't determine
    const allFilled = required.every((t) => formData.test_readings[t.key]);
    if (!allFilled) return null;
    const passFails = schema.filter((t) => t.unit === "pass/fail");
    const anyVisualFail = passFails.some((t) => {
      const v = (formData.test_readings[t.key] || "").toLowerCase();
      return v === "fail" || v === "f";
    });
    return anyVisualFail ? "FAIL" : "PASS";
  };

  // ── Offline save ──────────────────────────────────────────────────────────
  const saveAsDraft = async () => {
    const draft = { ...formData, status: "draft", _savedAt: new Date().toISOString() };
    await saveOfflineWO(draft);
    const wos = await getOfflineWOs();
    setPendingCount(wos.length);
    toast.success("💾 Draft saved — you can continue this later");
  };

  // ── Sync offline WOs ──────────────────────────────────────────────────────
  const syncOffline = async () => {
    if (!isOnline) { toast.error("No connection"); return; }
    setSyncing(true);
    try {
      const pending = await getOfflineWOs();
      if (!pending.length) { toast.info("Nothing to sync"); return; }
      const { data } = await axios.post(`${API}/sync/offline`, { work_orders: pending }, { headers: { Authorization: `Bearer ${token}` } });
      for (const s of data.synced) { if (s.offline_id) await clearOfflineWO(s.offline_id); }
      setPendingCount(0);
      toast.success(`✅ Synced ${data.synced.length} work order(s)`);
    } catch { toast.error("Sync failed — try again when connected"); }
    finally { setSyncing(false); }
  };

  // ── Submit ────────────────────────────────────────────────────────────────
  const submitWorkOrder = async (status = "completed") => {
    const overall = computeOverallResult();
    const payload = { ...formData, status, overall_result: overall };

    if (!isOnline) {
      await saveOfflineWO({ ...payload, _savedAt: new Date().toISOString() });
      const wos = await getOfflineWOs();
      setPendingCount(wos.length);
      toast.success("📴 Saved offline — tap Sync when connected");
      setStep(6);
      return;
    }

    setSubmitting(true);
    try {
      const { data: wo } = await axios.post(`${API}/workorders`, payload, { headers: { Authorization: `Bearer ${token}` } });
      setCreatedWO(wo);
      const photoIds = await uploadQueuedPhotos(wo.id);
      if (photoIds.length > 0) {
        await axios.put(`${API}/workorders/${wo.id}`, { ...payload, status, photo_ids: [...formData.photo_ids, ...photoIds] }, { headers: { Authorization: `Bearer ${token}` } });
      }
      await timer.stop(wo.id);
      if (signatureData && customerName) await saveSignature(wo.id);
      try {
        const { data: refreshedWO } = await axios.get(`${API}/workorders/${wo.id}`, { headers: { Authorization: `Bearer ${token}` } });
        setCreatedWO(refreshedWO);
      } catch { setCreatedWO(wo); }
      if (formData.offline_id) await clearOfflineWO(formData.offline_id).catch(() => {});
      toast.success(status === "draft" ? "Saved as draft" : "✅ Work order complete!");
      setStep(6);
    } catch (err) { toast.error(err.response?.data?.detail || "Save failed"); }
    finally { setSubmitting(false); }
  };

  const saveSignature = async (woId) => {
    try {
      await axios.post(`${API}/workorders/${woId}/signature`,
        { work_order_id: woId, signature_data: signatureData, customer_name: customerName, customer_email: customerEmail || null },
        { headers: { Authorization: `Bearer ${token}` } });
      toast.success("✍️ Signature saved");
    } catch { toast.error("Signature save failed"); }
  };

  const downloadBlob = (blob, filename) => {
    const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: filename });
    a.click();
    URL.revokeObjectURL(a.href);
  };

  const getPDFAsset = async (woId = createdWO?.id) => {
    if (!woId) throw new Error("No work order available");
    const { data } = await axios.get(`${API}/workorders/${woId}/pdf`, { headers: { Authorization: `Bearer ${token}` } });
    const bytes = Uint8Array.from(atob(data.content), (c) => c.charCodeAt(0));
    const blob = new Blob([bytes], { type: "application/pdf" });
    const file = new File([blob], data.filename, { type: "application/pdf" });
    return { blob, file, filename: data.filename };
  };

  const openDeviceEmailApp = async () => {
    if (!createdWO || !customerEmail) return;
    setPreparingEmail(true);
    try {
      const { blob, file, filename } = await getPDFAsset(createdWO.id);
      const subject = `Service Debrief — WO ${createdWO.wo_id}`;
      const body = [`Hi ${customerName || "there"},`, "", `Please find the attached Complico service debrief for work order ${createdWO.wo_id}.`, "", `Serial number: ${createdWO.serial_number || "N/A"}`, `Technician: ${user?.name || "Field Service Engineer"}`].join("\n");
      const fallbackBody = `${body}\n\nThe PDF has been downloaded — please attach ${filename} manually.`;
      const canShareFiles = typeof navigator !== "undefined" && typeof navigator.share === "function" && (!navigator.canShare || navigator.canShare({ files: [file] }));
      if (canShareFiles) { await navigator.share({ title: subject, text: body, files: [file] }); toast.success("Choose your email app from the share sheet"); return; }
      downloadBlob(blob, filename);
      window.location.href = `mailto:${encodeURIComponent(customerEmail)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(fallbackBody)}`;
      toast.info("PDF downloaded and email composer opened");
    } catch (err) { console.error(err); toast.error("Could not prepare the email draft"); }
    finally { setPreparingEmail(false); }
  };

  const exportJSON = (target = "native") => {
    if (!createdWO) return;
    const payload = target === "servicemax" ? (createdWO.fsm_payload || { WorkOrder: createdWO }) : createdWO;
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    downloadBlob(blob, target === "servicemax" ? `wo_${createdWO.wo_id}_servicemax.json` : `wo_${createdWO.wo_id}.json`);
    toast.success(target === "servicemax" ? "🔄 ServiceMax JSON downloaded" : "📦 JSON downloaded");
  };

  const exportPDF = async () => {
    if (!createdWO) return;
    try { const { blob, filename } = await getPDFAsset(createdWO.id); downloadBlob(blob, filename); toast.success("📄 PDF downloaded"); }
    catch { toast.error("PDF generation failed"); }
  };

  // ── Derived ───────────────────────────────────────────────────────────────
  const allComplianceChecked = Object.values(formData.compliance).every(Boolean);
  const compliantCount       = Object.values(formData.compliance).filter(Boolean).length;
  const testSchema           = TEST_SCHEMAS[formData.device_type] || [];
  const deviceTypes          = formData.industry === "biomedical" ? DEVICE_TYPES_3551 :
                               formData.industry === "test_and_tag" ? DEVICE_TYPES_3760 : [];

  // ── Sub-components ────────────────────────────────────────────────────────
  const StepIndicator = () => (
    <div className="flex items-center justify-center mb-6 overflow-x-auto pb-1">
      {STEPS.map((_, i) => (
        <div key={i} className="flex items-center">
          <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold transition-all flex-shrink-0
            ${i === step ? "bg-primary text-white ring-2 ring-primary/30 scale-110" :
              i < step  ? "bg-primary/30 text-primary" : "bg-muted text-muted-foreground"}`}>
            {i < step ? "✓" : i + 1}
          </div>
          {i < STEPS.length - 1 && <div className={`w-5 h-0.5 flex-shrink-0 ${i < step ? "bg-primary/40" : "bg-muted"}`} />}
        </div>
      ))}
    </div>
  );

  const TimerBadge = () => {
    const grade = timer.speedGrade;
    return (
      <div className="fixed top-4 right-4 z-50 bg-card border border-border rounded-xl px-3 py-2 shadow-lg backdrop-blur">
        <div className="flex items-center gap-2">
          <div className={`w-2 h-2 rounded-full ${isOnline ? "bg-green-500" : "bg-amber-500"} ${timer.isRunning ? "animate-pulse" : ""}`} />
          <div>
            <div className="text-base font-mono font-bold tracking-wider">{timer.formattedTime}</div>
            <div className={`text-xs font-medium ${grade.color}`}>{isOnline ? grade.label : "Offline"}</div>
          </div>
        </div>
      </div>
    );
  };

  const SyncBar = () => (
    <div className={`flex items-center justify-between px-4 py-2 rounded-lg text-sm mb-4 ${isOnline ? "bg-green-500/10 border border-green-500/20" : "bg-amber-500/10 border border-amber-500/20"}`}>
      <span className={isOnline ? "text-green-400" : "text-amber-400"}>
        {isOnline ? "🟢 Online" : "🟡 Offline — work orders save locally"}
      </span>
      {pendingCount > 0 && isOnline && (
        <Button size="sm" onClick={syncOffline} disabled={syncing} className="h-7 text-xs">
          {syncing ? "Syncing…" : `Sync ${pendingCount} pending`}
        </Button>
      )}
    </div>
  );

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div className="p-4 md:p-6 pb-24 max-w-2xl mx-auto">
      <TimerBadge />

      <div className="mb-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold">New Work Order</h1>
          <p className="text-sm text-muted-foreground">{STEP_LABELS[step]}</p>
        </div>
        <div className="flex gap-2">
          <Button variant="ghost" size="sm" onClick={startVoiceNarration} title="Read summary aloud">🔊</Button>
          <Button variant="ghost" size="sm" onClick={saveAsDraft} title="Save draft">💾</Button>
        </div>
      </div>

      <SyncBar />
      <StepIndicator />

      {/* ── STEP 0: INDUSTRY ─────────────────────────────────────────────── */}
      {step === 0 && (
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">Select the industry and we'll load the right test standards automatically.</p>
          <div className="grid grid-cols-1 gap-3">
            {INDUSTRIES.map((ind) => (
              <button key={ind.key}
                onClick={() => { selectIndustry(ind.key); }}
                className={`flex items-center gap-4 p-4 rounded-lg border text-left transition-all ${formData.industry === ind.key ? "border-primary bg-primary/10" : "border-border bg-card hover:border-primary/50"}`}>
                <span className="text-2xl">{ind.icon}</span>
                <div>
                  <p className="font-medium">{ind.label}</p>
                  <p className="text-xs text-muted-foreground">{ind.standard}</p>
                </div>
                {formData.industry === ind.key && <span className="ml-auto text-primary">✓</span>}
              </button>
            ))}
          </div>

          {formData.industry && deviceTypes.length > 0 && (
            <div className="space-y-2">
              <Label>Device Type</Label>
              {deviceTypes.map((dt) => (
                <button key={dt.key}
                  onClick={() => selectDeviceType(dt.key)}
                  className={`w-full flex items-center justify-between p-3 rounded-lg border text-left transition-all ${formData.device_type === dt.key ? "border-primary bg-primary/10" : "border-border bg-card hover:border-primary/50"}`}>
                  <div>
                    <p className="text-sm font-medium">{dt.label}</p>
                    <p className="text-xs text-muted-foreground">{dt.desc}</p>
                  </div>
                  {formData.device_type === dt.key && <span className="text-primary">✓</span>}
                </button>
              ))}
            </div>
          )}

          {formData.industry && !["biomedical", "test_and_tag"].includes(formData.industry) && (
            <div className="card-surface rounded-lg p-4 border border-amber-500/30 bg-amber-500/10">
              <p className="text-sm font-medium text-amber-400 mb-1">Demo Mode Available</p>
              <p className="text-xs text-muted-foreground mb-3">Specific measurements for this industry vary by equipment. Run a demo to see the app structure.</p>
              <Button variant="outline" size="sm" onClick={loadDemo} className="w-full">Run Demo</Button>
            </div>
          )}

          <Button onClick={() => setStep(1)} disabled={!formData.industry || (["biomedical","test_and_tag"].includes(formData.industry) && !formData.device_type)} className="w-full h-12">
            Next: Capture →
          </Button>
        </div>
      )}

      {/* ── STEP 1: CAPTURE ──────────────────────────────────────────────── */}
      {step === 1 && (
        <div className="space-y-6">
          {showScanner && <BarcodeScanner onDetected={onBarcodeDetected} onClose={() => setShowScanner(false)} />}
          <input type="file" accept="image/*" capture="environment" ref={fileInputRef} onChange={handleImageCapture} className="hidden" />

          <div className="card-surface rounded-lg p-6 text-center space-y-3">
            <Button onClick={(e) => { e.preventDefault(); e.stopPropagation(); setShowScanner(true); }} disabled={scanning} className="w-full h-20 text-lg" data-testid="scan-button">
              📷 Scan Barcode
            </Button>
            <button type="button" onClick={(e) => { e.preventDefault(); e.stopPropagation(); fileInputRef.current?.click(); }} disabled={scanning} className="text-xs text-muted-foreground underline underline-offset-2">
              {scanning ? "Scanning…" : "or scan label / text with camera"}
            </button>
          </div>

          {ocrResult && (
            <div className="card-surface rounded-lg p-3 flex items-center justify-between">
              <div className="text-sm"><span className="font-medium">Scan result</span><span className="text-muted-foreground ml-2">({ocrResult.engine_used})</span></div>
              <div className="flex items-center gap-2">
                {ocrResult.barcodes?.length > 0 && <Badge variant="secondary">🔍 {ocrResult.barcodes.length} barcode</Badge>}
                <Badge variant="outline">{Math.round(ocrResult.confidence * 100)}%</Badge>
              </div>
            </div>
          )}

          <div className="flex items-center gap-3 card-surface rounded-lg p-3">
            <Button variant="ghost" size="sm" onClick={captureGPS} disabled={gpsStatus === "fetching"} className="shrink-0">
              {gpsStatus === "ok" ? "📍" : gpsStatus === "fetching" ? "⏳" : "🗺️"}
              {gpsStatus === "ok" ? " Captured" : " Tag Location"}
            </Button>
            {formData.gps_lat && <span className="text-xs text-muted-foreground truncate">{formData.gps_lat.toFixed(5)}, {formData.gps_lng?.toFixed(5)}</span>}
          </div>

          <div className="space-y-4">
            <div className="flex items-center gap-2 text-xs text-muted-foreground">
              <span className="bg-primary/20 text-primary px-2 py-0.5 rounded">{formData.industry?.replace(/_/g," ")}</span>
              <span>{formData.standard}</span>
              {formData.device_type && <span className="bg-card border border-border px-2 py-0.5 rounded">{formData.device_type.replace(/_/g," ")}</span>}
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1"><Label>WO ID *</Label><Input value={formData.wo_id} onChange={(e) => updateForm("wo_id", e.target.value)} placeholder="WO123456" className="h-12" data-testid="wo-id-input" /></div>
              <div className="space-y-1"><Label>Serial Number *</Label><Input value={formData.serial_number} onChange={(e) => updateForm("serial_number", e.target.value)} onBlur={(e) => { fetchSuggestions(); fetchAssetHistory(e.target.value); }} placeholder="SN12345678" className="h-12" data-testid="serial-number-input" /></div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1"><Label>Asset ID</Label><Input value={formData.asset_id} onChange={(e) => updateForm("asset_id", e.target.value)} placeholder="EQ001234" className="h-12" /></div>
              <div className="space-y-1"><Label>Model</Label><Input value={formData.model} onChange={(e) => updateForm("model", e.target.value)} placeholder="Alaris 8015" className="h-12" /></div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1"><Label>Manufacturer</Label><Input value={formData.manufacturer} onChange={(e) => updateForm("manufacturer", e.target.value)} placeholder="BD" className="h-12" /></div>
              <div className="space-y-1"><Label>Location</Label><Input value={formData.location} onChange={(e) => updateForm("location", e.target.value)} placeholder="Ward 5B" className="h-12" /></div>
            </div>
          </div>

          {assetHistory && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 text-sm">
              <div className="flex items-center gap-2 font-medium mb-1">
                📋 Known equipment — {assetHistory.total_services} prior service{assetHistory.total_services > 1 ? "s" : ""}
                {assetHistory.open_issues > 0 && <Badge className="bg-red-500/20 text-red-400">{assetHistory.open_issues} open issue</Badge>}
              </div>
              {assetHistory.history[0] && <p className="text-muted-foreground text-xs">Last: {assetHistory.history[0].problem_description?.slice(0, 80)}</p>}
            </div>
          )}

          <div className="flex gap-3">
            <Button variant="outline" onClick={() => setStep(0)} className="flex-1 h-12">← Back</Button>
            <Button onClick={() => setStep(2)} disabled={!formData.wo_id || !formData.serial_number} className="flex-1 h-12" data-testid="next-to-readings">Next: Readings →</Button>
          </div>
        </div>
      )}

      {/* ── STEP 2: READINGS ─────────────────────────────────────────────── */}
      {step === 2 && (
        <div className="space-y-4">
          {demoMode && <div className="bg-amber-500/10 border border-amber-500/30 rounded-lg p-3 text-xs text-amber-400">⚡ Demo data loaded — edit any values before proceeding</div>}

          {testSchema.length > 0 ? (
            <>
              <div className="flex items-center justify-between">
                <h3 className="font-medium text-sm">{formData.standard} — {formData.device_type?.replace(/_/g," ")}</h3>
                <Badge variant="outline" className="text-xs">{testSchema.length} tests</Badge>
              </div>

              <div className="space-y-3">
                {testSchema.map((test) => (
                  <div key={test.key} className="card-surface rounded-lg p-3">
                    <div className="flex items-center justify-between mb-1">
                      <Label className="text-sm">{test.label}</Label>
                      {test.limit && <span className="text-xs text-muted-foreground">{test.limit}</span>}
                    </div>
                    {isPassFail(test.unit) ? (
                      <div className="flex gap-2">
                        {["pass","fail"].map((v) => (
                          <button key={v} onClick={() => updateReading(test.key, v)}
                            className={`flex-1 py-2 rounded text-sm font-medium transition-all ${formData.test_readings[test.key] === v ? (v === "pass" ? "bg-green-500 text-white" : "bg-red-500 text-white") : "bg-muted text-muted-foreground hover:bg-muted/80"}`}>
                            {v === "pass" ? "✓ Pass" : "✗ Fail"}
                          </button>
                        ))}
                      </div>
                    ) : (
                      <div className="flex items-center gap-2">
                        <Input value={formData.test_readings[test.key] || ""} onChange={(e) => updateReading(test.key, e.target.value)}
                          placeholder={`Enter ${test.unit}`} className="h-10 flex-1" inputMode="decimal" />
                        <span className="text-xs text-muted-foreground w-10 text-right">{test.unit}</span>
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {/* Overall result */}
              <div className="card-surface rounded-lg p-4 flex items-center justify-between">
                <span className="text-sm font-medium">Overall Result</span>
                <div className="flex gap-2">
                  {["PASS","FAIL"].map((v) => (
                    <button key={v} onClick={() => updateForm("overall_result", v)}
                      className={`px-4 py-1.5 rounded text-sm font-bold transition-all ${formData.overall_result === v ? (v === "PASS" ? "bg-green-500 text-white" : "bg-red-500 text-white") : "bg-muted text-muted-foreground"}`}>
                      {v}
                    </button>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <div className="card-surface rounded-lg p-6 text-center space-y-3">
              <p className="text-muted-foreground text-sm">No test schema for this industry/device type yet.</p>
              {formData.industry && DEMO_READINGS[formData.industry] && (
                <Button variant="outline" onClick={loadDemo}>Load Demo Readings</Button>
              )}
            </div>
          )}

          <div className="flex gap-3">
            <Button variant="outline" onClick={() => setStep(1)} className="flex-1 h-12">← Back</Button>
            <Button onClick={() => setStep(3)} className="flex-1 h-12">Next: Details →</Button>
          </div>
        </div>
      )}

      {/* ── STEP 3: STRUCTURE ────────────────────────────────────────────── */}
      {step === 3 && (
        <div className="space-y-6">
          {suggestions.length > 0 && (
            <div className="card-surface rounded-lg p-4 border-l-4 border-primary">
              <h4 className="font-medium mb-3 text-sm">⚡ Smart Suggestions</h4>
              <div className="space-y-2">
                {suggestions.map((s, i) => (
                  <div key={i} className="flex items-center justify-between bg-secondary/50 rounded p-2">
                    <div><span className="text-sm font-medium capitalize">{s.field.replace(/_/g, " ")}</span><span className="text-xs text-muted-foreground ml-2">{Math.round(s.confidence * 100)}% match</span></div>
                    <Button size="sm" variant="ghost" onClick={() => applySuggestion(s)}>Apply</Button>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="space-y-4">
            <div className="space-y-1"><Label>Problem Description</Label><Textarea value={formData.problem_description} onChange={(e) => updateForm("problem_description", e.target.value)} placeholder="Describe the issue or reason for service..." className="min-h-24" data-testid="problem-description-input" /></div>
            <div className="space-y-1"><Label>Work Performed</Label><Textarea value={formData.work_performed} onChange={(e) => updateForm("work_performed", e.target.value)} placeholder="Describe work completed..." className="min-h-24" data-testid="work-performed-input" /></div>
            <div className="space-y-1">
              <Label>Risk Level</Label>
              <Select value={formData.risk_level} onValueChange={(v) => updateForm("risk_level", v)}>
                <SelectTrigger className="h-12"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {["Low","Medium","High"].map((r) => (
                    <SelectItem key={r} value={r}><span className={r === "Low" ? "text-green-500" : r === "Medium" ? "text-amber-500" : "text-red-500"}>{r === "Low" ? "🟢" : r === "Medium" ? "🟡" : "🔴"} {r}</span></SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label>Parts Used</Label>
              <div className="flex gap-2">
                <Input value={partsInput} onChange={(e) => setPartsInput(e.target.value)} placeholder="Part number or description" className="h-12" onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), addPart())} data-testid="parts-input" />
                <Button onClick={addPart} variant="secondary" className="h-12 px-6">Add</Button>
              </div>
              {formData.parts_used.length > 0 && (
                <div className="flex flex-wrap gap-2 mt-2">
                  {formData.parts_used.map((p, i) => (<Badge key={i} variant="secondary" className="pr-1">{p}<button onClick={() => removePart(i)} className="ml-2 hover:text-destructive">×</button></Badge>))}
                </div>
              )}
            </div>
            <div className="space-y-2">
              <Label>Photo Documentation</Label>
              <input type="file" accept="image/*" ref={photoInputRef} onChange={handlePhotoUpload} className="hidden" multiple />
              <Button variant="outline" onClick={() => photoInputRef.current?.click()} className="w-full h-10">📷 Add Photo Evidence</Button>
              {photos.length > 0 && (
                <div className="grid grid-cols-4 gap-2 mt-2">
                  {photos.map((ph) => (
                    <div key={ph.id} className="relative aspect-square rounded overflow-hidden bg-muted">
                      <img src={ph.preview} alt="" className="w-full h-full object-cover" />
                      {ph.uploading && <div className="absolute inset-0 bg-black/50 flex items-center justify-center text-white text-xs">⏳</div>}
                      <button onClick={() => removePhoto(ph.id)} className="absolute top-0.5 right-0.5 bg-black/60 text-white rounded-full w-5 h-5 flex items-center justify-center text-xs">×</button>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="space-y-1"><Label>Technician Notes</Label><Textarea value={formData.technician_notes} onChange={(e) => updateForm("technician_notes", e.target.value)} placeholder="Additional notes..." className="min-h-20" data-testid="technician-notes-input" /></div>
          </div>

          {/* Compliance — only shown for biomedical (3551) */}
          {formData.industry === "biomedical" && (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-medium">AS/NZS 3551 Compliance</h3>
                <Badge className={allComplianceChecked ? "bg-green-500/20 text-green-400" : "bg-amber-500/20 text-amber-400"}>{compliantCount}/7</Badge>
              </div>
              {[
                { key: "electrical_safety",       label: "Electrical Safety Test (§5.3)" },
                { key: "performance_verification", label: "Performance Verification (§5.4)" },
                { key: "calibration",              label: "Calibration (§5.5)" },
                { key: "visual_inspection",        label: "Visual Inspection (§5.6)" },
                { key: "parts_traceability",       label: "Parts Traceability (§6.2)" },
                { key: "risk_assessment",          label: "Risk Assessment (§4.3)" },
                { key: "documentation",            label: "Documentation (§7.1)" },
              ].map(({ key, label }) => (
                <div key={key} className="flex items-center justify-between py-2 border-b border-border/50">
                  <Label className="cursor-pointer flex-1">{label}</Label>
                  <Switch id={key} checked={formData.compliance[key]} onCheckedChange={(v) => updateCompliance(key, v)} data-testid={`compliance-${key}`} />
                </div>
              ))}
            </div>
          )}

          <div className="flex gap-3">
            <Button variant="outline" onClick={() => setStep(2)} className="flex-1 h-12">← Back</Button>
            <Button onClick={() => setStep(4)} className="flex-1 h-12" data-testid="next-to-review">Review →</Button>
          </div>
        </div>
      )}

      {/* ── STEP 4: REVIEW ───────────────────────────────────────────────── */}
      {step === 4 && (
        <div className="space-y-5">
          <div className="card-surface rounded-lg p-4 space-y-4">
            <h3 className="font-medium">Summary</h3>
            <div className="grid grid-cols-2 gap-3 text-sm">
              {[["WO ID", formData.wo_id], ["Serial", formData.serial_number], ["Model", formData.model || "—"], ["Location", formData.location || "—"], ["Parts", `${formData.parts_used.length} items`], ["Photos", `${photos.length} attached`]].map(([label, val]) => (
                <div key={label}><p className="text-muted-foreground text-xs">{label}</p><p className="font-medium">{val}</p></div>
              ))}
            </div>
            <div className="flex items-center gap-2 pt-1 flex-wrap">
              <span className="text-xs text-muted-foreground">Risk:</span>
              <Badge className={formData.risk_level === "High" ? "bg-red-500/20 text-red-400" : formData.risk_level === "Medium" ? "bg-amber-500/20 text-amber-400" : "bg-green-500/20 text-green-400"}>{formData.risk_level}</Badge>
              {formData.overall_result && <><span className="text-xs text-muted-foreground ml-2">Result:</span><Badge className={formData.overall_result === "PASS" ? "bg-green-500/20 text-green-400" : "bg-red-500/20 text-red-400"}>{formData.overall_result}</Badge></>}
            </div>
          </div>

          {testSchema.length > 0 && (
            <div className="card-surface rounded-lg p-4">
              <h3 className="font-medium text-sm mb-3">Test Readings</h3>
              <div className="space-y-1">
                {testSchema.map((t) => (
                  <div key={t.key} className="flex justify-between text-sm py-1 border-b border-border/30">
                    <span className="text-muted-foreground">{t.label}</span>
                    <span className={`font-medium ${formData.test_readings[t.key] === "fail" ? "text-red-400" : formData.test_readings[t.key] === "pass" ? "text-green-400" : ""}`}>
                      {formData.test_readings[t.key] ? `${formData.test_readings[t.key]} ${!isPassFail(t.unit) ? t.unit : ""}` : "—"}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="card-surface rounded-lg p-4 bg-primary/5 border-primary/20 border">
            <div className="flex items-center justify-between">
              <div><p className="text-xs text-muted-foreground">Elapsed time</p><p className="text-2xl font-mono font-bold text-primary">{timer.formattedTime}</p><p className={`text-sm font-medium ${timer.speedGrade.color}`}>{timer.speedGrade.label}</p></div>
              <div className="text-right"><p className="text-xs text-muted-foreground">vs 14.5 min manual</p><p className="text-xl font-mono font-bold text-green-400">~{timer.formattedTimeSaved} saved</p></div>
            </div>
          </div>

          <div className="flex gap-3">
            <Button variant="outline" onClick={() => setStep(3)} className="flex-1 h-12">← Back</Button>
            <Button onClick={() => setStep(5)} className="flex-1 h-12" data-testid="next-to-sign">Sign Off →</Button>
          </div>
        </div>
      )}

      {/* ── STEP 5: SIGN ─────────────────────────────────────────────────── */}
      {step === 5 && (
        <div className="space-y-5">
          <div className="card-surface rounded-lg p-4 space-y-4">
            <h3 className="font-medium">Customer Acknowledgment</h3>
            <p className="text-sm text-muted-foreground">Customer signature confirms service is complete and satisfactory.</p>
            <div className="space-y-1"><Label>Customer Name *</Label><Input value={customerName} onChange={(e) => setCustomerName(e.target.value)} placeholder="Jane Doe" className="h-12" data-testid="customer-name-input" /></div>
            <div className="space-y-1"><Label>Customer Email (for PDF receipt)</Label><Input type="email" value={customerEmail} onChange={(e) => setCustomerEmail(e.target.value)} placeholder="jane@hospital.com" className="h-12" data-testid="customer-email-input" /></div>
            <div className="space-y-1"><Label>Signature</Label><SignaturePad onSave={setSignatureData} onClear={() => setSignatureData(null)} />{signatureData && <p className="text-xs text-green-400">✅ Signature captured</p>}</div>
            {customerEmail && (
              <div className="flex items-center gap-3 p-3 bg-secondary/50 rounded-lg">
                <Switch id="send_email" checked={sendEmail} onCheckedChange={setSendEmail} data-testid="send-email-toggle" />
                <Label htmlFor="send_email" className="cursor-pointer text-sm">Prepare email in device share sheet / email app</Label>
              </div>
            )}
          </div>
          <div className="flex gap-3">
            <Button variant="outline" onClick={() => setStep(4)} className="flex-1 h-12">← Back</Button>
            <Button variant="secondary" onClick={() => submitWorkOrder("draft")} disabled={submitting} className="h-12 px-5">Draft</Button>
            <Button onClick={() => submitWorkOrder("completed")} disabled={submitting || !customerName} className="flex-1 h-12" data-testid="submit-wo-button">
              {submitting ? "Saving…" : "✅ Complete WO"}
            </Button>
          </div>
        </div>
      )}

      {/* ── STEP 6: EXPORT ───────────────────────────────────────────────── */}
      {step === 6 && (
        <div className="space-y-5">
          <div className="card-surface rounded-lg p-6 text-center">
            <div className="w-16 h-16 mx-auto mb-3 rounded-full bg-green-500/20 flex items-center justify-center text-3xl">✅</div>
            <h2 className="text-xl font-bold mb-1">{createdWO ? `Done! WO ${createdWO.wo_id}` : "Saved Offline"}</h2>
            {!isOnline && <p className="text-sm text-amber-400 mt-2">📴 Stored locally — tap Sync when connected</p>}
            <div className="mt-4 p-4 bg-primary/10 rounded-lg">
              <p className="text-xs text-muted-foreground">Completed in</p>
              <p className="text-3xl font-mono font-bold text-primary">{timer.formattedTime}</p>
              <p className={`text-sm font-medium mt-1 ${timer.speedGrade.color}`}>{timer.speedGrade.label}</p>
              <p className="text-sm text-green-400 mt-1">~{timer.formattedTimeSaved} saved vs paper entry</p>
            </div>
          </div>

          {createdWO && (
            <div className="space-y-3">
              <h3 className="font-medium">Export & Share</h3>
              <Button variant="outline" onClick={exportPDF} className="w-full h-14 justify-start" data-testid="export-pdf">📄 Download PDF {signatureData && <Badge className="ml-auto" variant="secondary">Signed</Badge>}</Button>
              <Button variant="outline" onClick={() => exportJSON("native")} className="w-full h-14 justify-start">📦 Download JSON</Button>
              <Button variant="outline" onClick={() => exportJSON("servicemax")} className="w-full h-14 justify-start">🔄 ServiceMax JSON</Button>
              {customerEmail && sendEmail && (
                <div className="p-4 bg-green-500/10 border border-green-500/20 rounded-lg text-sm space-y-3">
                  <p className="font-medium text-green-400">📧 Ready to send to {customerEmail}</p>
                  <Button onClick={openDeviceEmailApp} disabled={preparingEmail} className="w-full h-11">{preparingEmail ? "Preparing email…" : "Open in Email App"}</Button>
                </div>
              )}
            </div>
          )}

          {pendingCount > 0 && isOnline && (
            <Button onClick={syncOffline} disabled={syncing} variant="outline" className="w-full h-12">
              {syncing ? "Syncing…" : `🔄 Sync ${pendingCount} offline work order(s)`}
            </Button>
          )}

          <div className="flex gap-3">
            <Button variant="outline" onClick={() => navigate("/dashboard")} className="flex-1 h-12">Dashboard</Button>
            <Button onClick={() => {
              setFormData({ ...initialFormData, offline_id: genOfflineId() });
              setOcrResult(null); setSuggestions([]); setCreatedWO(null);
              setSignatureData(null); setCustomerName(""); setCustomerEmail("");
              setSendEmail(false); setPreparingEmail(false); setPhotos([]);
              setAssetHistory(null); setDemoMode(false);
              timer.reset(); timer.start(); setStep(0);
            }} className="flex-1 h-12" data-testid="new-wo-again">+ New WO</Button>
          </div>
        </div>
      )}
    </div>
  );
}
