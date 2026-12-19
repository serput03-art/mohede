// Peluncur Windows .NET Framework. Semua konten aplikasi berasal dari HTML di sisinya.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

class Pembuka {
    [STAThread]
    static int Main() {
        string berkas = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "KotaPasang.html");
        if (!File.Exists(berkas)) {
            MessageBox.Show("Ekstrak seluruh ZIP agar KotaPasang.html berada di samping peluncur.", "Kota Pasang");
            return 1;
        }
        try {
            var lokasi = new [] { Environment.SpecialFolder.ProgramFilesX86, Environment.SpecialFolder.ProgramFiles };
            foreach (string aplikasi in new [] { @"Microsoft\Edge\Application\msedge.exe", @"Google\Chrome\Application\chrome.exe" }) {
                foreach (var folder in lokasi) {
                    string induk = Environment.GetFolderPath(folder);
                    if (String.IsNullOrEmpty(induk)) continue;
                    string exe = Path.Combine(induk, aplikasi);
                    if (!File.Exists(exe)) continue;
                    Process.Start(new ProcessStartInfo(exe, "--app=\"" + new Uri(berkas).AbsoluteUri + "\" --window-size=1280,790") { UseShellExecute = false });
                    return 0;
                }
            }
            Process.Start(new ProcessStartInfo(berkas) { UseShellExecute = true });
            return 0;
        }
        catch (Exception) {
            MessageBox.Show("Buka KotaPasang.html dengan peramban WebGL 2 untuk bermain.", "Kota Pasang");
            return 2;
        }
    }
}
