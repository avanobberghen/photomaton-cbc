// Script Google Apps Script du photomaton : reçoit chaque portrait envoyé par la page
// (index.html) et l'envoie par email, photo en pièce jointe.
// Optionnel : range aussi une copie dans un dossier Google Drive.
// Installation et déploiement : voir README.md, partie 2.

// ====== RÉGLAGES (à renseigner) ======
const EMAIL_DEST = 'VOTRE_ADRESSE@EXEMPLE.FR';  // adresse qui reçoit les portraits
const DOSSIER_ID = '';                          // optionnel : ID d'un dossier Drive pour garder une copie, sinon vide
const CODE = 'VOTRE_CODE_PARTAGE';              // même valeur que CONFIG.code dans index.html
// =====================================

function doPost(e) {
  try {
    const d = JSON.parse(e.postData.contents);
    if (CODE && d.code !== CODE) return repondre({ ok: false, erreur: 'code' });
    const nom = String(d.filename || 'portrait.png').normalize('NFC').replace(/[^\p{L}\p{N}_.+\-]/gu, '_').slice(0, 150);
    const image = Utilities.newBlob(Utilities.base64Decode(d.image), 'image/png', nom);
    if (image.getBytes().length > 8 * 1024 * 1024) return repondre({ ok: false, erreur: 'taille' });
    const roles = (d.roles || []).join(', ');
    let lien = '';
    if (DOSSIER_ID) {
      const fichier = DriveApp.getFolderById(DOSSIER_ID).createFile(image);
      fichier.setDescription(`${d.nom} · ${roles}`);
      lien = `\n\nCopie Drive : ${fichier.getUrl()}`;
    }
    MailApp.sendEmail({
      to: EMAIL_DEST,
      subject: `Nouveau portrait CBC : ${d.nom}`,
      body: `${d.nom}\nRôle(s) : ${roles}${lien}`,
      attachments: [image]
    });
    return repondre({ ok: true });
  } catch (err) {
    return repondre({ ok: false, erreur: String(err) });
  }
}

function repondre(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

// Test : dans l'éditeur, sélectionnez « testEnvoi » dans la barre du haut puis cliquez sur « Exécuter ».
// Un email de test part vers EMAIL_DEST ; le journal affiche le résultat et le quota restant.
function testEnvoi() {
  const pixel = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=';
  const r = doPost({ postData: { contents: JSON.stringify({
    code: CODE, nom: 'Test photomaton', roles: ['Test'], filename: 'test.png', image: pixel
  }) } });
  Logger.log(r.getContent());
  Logger.log('Emails restants aujourd\'hui : ' + MailApp.getRemainingDailyQuota());
}
