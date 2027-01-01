function addTokenToIndexedDB(){
    return new Promise((resolve)=>{
        const request = indexedDB.open('keyval-store', 1);
        request.onsuccess = function(event) {
            const db = event.target.result;
            const transaction = db.transaction(['keyval'], 'readwrite').objectStore("keyval");
            let action = transaction.get("pizzax::base");
            action.onsuccess = (event)=>{
                const data = event.target.result;
                const verKey = location.hostname + "/" + window.userAccount.id;
                console.log(data);
                if(data.accountInfos == undefined){
                    data.accountInfos = {};
                }
                if(data.accountTokens == undefined){
                    data.accountTokens = {};
                }
                data.accountInfos[verKey] = window.userAccount;
                data.accountTokens[verKey] = window.userAccount.token;
                const requestUpdate = transaction.put(data, "pizzax::base");
                requestUpdate.onsuccess = resolve;
                requestUpdate.onerror = resolve;
            };
            action.onerror = resolve;
        }
        request.onerror = resolve;
    })
}

(async ()=>{
    let target_flag = document.querySelector('meta[name="x-target"]').getAttribute("value");
    // Android (WebMessageListener)
    if(target_flag == "android-v1"){
        window.MisskeyKeycloakSDK.postMessage(JSON.stringify({event: "logined", account: window.userAccount}));
        return;
    }
    // Write account data
    if("preferences" in localStorage){
        let prefer = JSON.parse(localStorage.preferences);
        let alreadyThere = false;
        for(userDoc of prefer.preferences.accounts[0][1]){
            if(userDoc[1].username == window.userAccount.username){
                alreadyThere = true;
                break;
            }
        }
        if(!alreadyThere){
            localStorage.account = JSON.stringify(window.userAccount);
            prefer.preferences.accounts[0][1].push([
                location.hostname, {"id": window.userAccount.id, "username": window.userAccount.username}
            ]);
            localStorage.preferences = JSON.stringify(prefer);
            await addTokenToIndexedDB();
        }
    } else {
        localStorage.account = JSON.stringify(window.userAccount);
    }
    // Popup flag
    let popup_flag = (target_flag == "popup" && window.opener?.location?.hostname == window.location.hostname);
    // Deliver reload event
    let reload = new BroadcastChannel("native:reload");
    reload.postMessage(null);
    reload.close();
    // Close this window
    if(popup_flag) window.close(); else location.assign("/");
})();