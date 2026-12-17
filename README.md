# Mandi prices

Mobile price board for cotton and dals in Vidarbha and Marathwada. Live at https://rangnenwars.github.io/mandi-prices/

## Saving registrations
1. Create a new Google Sheet (keep it private, separate from the price history).
2. Extensions > Apps Script, paste:

```js
function doPost(e) {
  var d = JSON.parse(e.postData.contents);
  var ss = SpreadsheetApp.getActive();
  var s = ss.getSheetByName('Registrations') || ss.insertSheet('Registrations');
  if (s.getLastRow() == 0) s.appendRow(['time', 'name', 'mobile']);
  s.appendRow([d.at, d.name, "'" + d.phone]);
  return ContentService.createTextOutput('ok');
}
```
3. Deploy > New deployment > Web app. Execute as: Me. Who has access: Anyone. Copy the web app URL.
4. Put that URL in `REG_URL` near the top of the script in `index.html` and commit.
