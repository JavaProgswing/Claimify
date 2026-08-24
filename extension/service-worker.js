const MENU_ID = "claimify-verify-selection";

chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: MENU_ID,
      title: 'Verify "%s" with Claimify',
      contexts: ["selection"],
    });
  });
});

chrome.contextMenus.onClicked.addListener((info, tab) => {
  if (info.menuItemId !== MENU_ID || !info.selectionText) return;

  const pendingClaim = info.selectionText.trim().slice(0, 2000);
  chrome.storage.local.set({
    pendingClaim,
    pendingPage: {
      kind: "Selection",
      title: tab?.title || "",
      url: info.pageUrl || tab?.url || "",
    },
  });
  chrome.action.setBadgeBackgroundColor({ color: "#31d6a3" });
  chrome.action.setBadgeText({ text: "1" });
});
