#[tauri::command]
fn get_app_info() -> serde_json::Value {
    serde_json::json!({
        "name": "OPSPILOT",
        "version": env!("CARGO_PKG_VERSION"),
        "developer": "KISHORE M.",
        "tagline": "One Platform. Complete IT Control."
    })
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .invoke_handler(tauri::generate_handler![get_app_info])
        .run(tauri::generate_context!())
        .expect("error while running OPSPILOT desktop application");
}
