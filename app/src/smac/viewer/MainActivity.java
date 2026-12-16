package smac.viewer;

import android.app.Activity;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.view.View;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Collections;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Opens a save with the document picker, runs the ARM64 loader on it and shows the map. */
public final class MainActivity extends Activity {
  private static final int PICK = 1;
  private static final String HOST = "smac.invalid";
  private static final Pattern YEAR = Pattern.compile("(?m)^mission-year (-?\\d+)$");
  private static final Pattern BASES = Pattern.compile("(?m)^own-bases \\d+ of (\\d+):");
  private static final Pattern KNOWN = Pattern.compile("(?m)^known-tiles (\\d+) of \\d+$");

  private final ExecutorService worker = Executors.newSingleThreadExecutor();
  private final AtomicInteger generation = new AtomicInteger();
  private volatile Process process;
  private volatile byte[] mapCsv;
  private TextView status;
  private WebView web;

  /** The status line and, after a successful load, the map CSV. */
  private static final class Outcome {
    final String message;
    final byte[] csv;

    Outcome(String message, byte[] csv) {
      this.message = message;
      this.csv = csv;
    }
  }

  @Override
  protected void onCreate(Bundle state) {
    super.onCreate(state);
    LinearLayout root = new LinearLayout(this);
    root.setOrientation(LinearLayout.VERTICAL);
    root.setFitsSystemWindows(true);
    Button open = new Button(this);
    open.setAllCaps(false);
    open.setText("Apri salvataggio");
    open.setOnClickListener(view -> pick());
    status = new TextView(this);
    status.setPadding(24, 8, 24, 8);
    status.setText("Nessun salvataggio aperto.");
    web = new WebView(this);
    WebSettings settings = web.getSettings();
    settings.setJavaScriptEnabled(true);
    settings.setAllowFileAccess(false);
    settings.setAllowContentAccess(false);
    settings.setCacheMode(WebSettings.LOAD_NO_CACHE);
    web.setWebViewClient(new LocalOrigin());
    web.setVisibility(View.GONE);
    root.addView(open);
    root.addView(status);
    root.addView(web, new LinearLayout.LayoutParams(-1, 0, 1f));
    setContentView(root);
  }

  @Override
  protected void onDestroy() {
    stopLoader();
    worker.shutdownNow();
    web.destroy();
    super.onDestroy();
  }

  private void pick() {
    Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);
    intent.addCategory(Intent.CATEGORY_OPENABLE);
    intent.setType("*/*");
    intent.putExtra(
        DocumentsContract.EXTRA_INITIAL_URI,
        DocumentsContract.buildDocumentUri(
            "com.android.externalstorage.documents", "primary:Download"));
    startActivityForResult(intent, PICK);
  }

  @Override
  protected void onActivityResult(int request, int result, Intent data) {
    if (request != PICK || result != RESULT_OK || data == null || data.getData() == null) {
      return;
    }
    Uri uri = data.getData();
    String name = displayName(uri);
    int run = stopLoader();
    status.setText(name + ": caricamento…");
    web.setVisibility(View.GONE);
    worker.execute(
        () -> {
          Outcome outcome = load(uri, name, run);
          runOnUiThread(() -> show(run, outcome));
        });
  }

  /** Invalidates the running load, kills its process and returns the new generation. */
  private int stopLoader() {
    int run = generation.incrementAndGet();
    Process running = process;
    if (running != null) {
      running.destroy();
    }
    return run;
  }

  private void show(int run, Outcome outcome) {
    if (run != generation.get()) {
      return;
    }
    status.setText(outcome.message);
    mapCsv = outcome.csv;
    if (outcome.csv != null) {
      web.loadUrl("https://" + HOST + "/index.html?app");
      web.setVisibility(View.VISIBLE);
    }
  }

  private String displayName(Uri uri) {
    try (Cursor cursor =
        getContentResolver()
            .query(uri, new String[] {OpenableColumns.DISPLAY_NAME}, null, null, null)) {
      if (cursor != null && cursor.moveToFirst() && !cursor.isNull(0)) {
        return cursor.getString(0);
      }
    }
    return String.valueOf(uri.getLastPathSegment());
  }

  /** Runs on the worker thread, with its own directory under the cache. */
  private Outcome load(Uri uri, String name, int run) {
    File dir = null;
    try {
      dir = Files.createTempDirectory(getCacheDir().toPath(), "load").toFile();
      File save = new File(dir, "save.sav");
      File guest = new File(dir, "guest.bin");
      File csv = new File(dir, "map.csv");
      File report = new File(dir, "report.txt");
      File errors = new File(dir, "errors.txt");
      try (InputStream in = getContentResolver().openInputStream(uri)) {
        if (in == null) {
          throw new IOException("file non leggibile");
        }
        Files.copy(in, save.toPath());
      }
      try (InputStream in = getAssets().open("guest.bin")) {
        Files.copy(in, guest.toPath());
      }
      int code = execute(run, save, csv, errors, guest.getPath(), "--map-csv");
      if (code == 0) {
        code = execute(run, save, report, errors, guest.getPath());
      }
      if (code != 0) {
        String reason = firstLine(errors);
        return new Outcome(
            code == 2
                ? name + ": file non valido (" + reason + ")."
                : name + ": errore del caricatore, codice " + code + " (" + reason + ").",
            null);
      }
      String text = new String(Files.readAllBytes(report.toPath()), StandardCharsets.UTF_8);
      String year = find(YEAR, text);
      String bases = find(BASES, text);
      String known = find(KNOWN, text);
      if (!text.contains("\nreturned clean\n") || year == null || bases == null || known == null) {
        return new Outcome(name + ": file non valido (rapporto incompleto).", null);
      }
      return new Outcome(
          name + ": anno " + year + ", basi " + bases + ", caselle conosciute " + known,
          Files.readAllBytes(csv.toPath()));
    } catch (InterruptedException e) {
      return new Outcome(name + ": annullato.", null);
    } catch (IOException e) {
      return new Outcome(name + ": errore: " + e.getMessage(), null);
    } finally {
      if (dir != null) {
        File[] files = dir.listFiles();
        if (files != null) {
          for (File file : files) {
            file.delete();
          }
        }
        dir.delete();
      }
    }
  }

  private int execute(int run, File input, File output, File errors, String... arguments)
      throws IOException, InterruptedException {
    String[] command = new String[arguments.length + 1];
    command[0] = getApplicationInfo().nativeLibraryDir + "/libsmacload.so";
    System.arraycopy(arguments, 0, command, 1, arguments.length);
    if (run != generation.get()) {
      throw new InterruptedException();
    }
    Process started =
        new ProcessBuilder(command)
            .redirectInput(input)
            .redirectOutput(output)
            .redirectError(errors)
            .start();
    process = started;
    try {
      int code = started.waitFor();
      if (run != generation.get()) {
        throw new InterruptedException();
      }
      return code;
    } finally {
      process = null;
      started.destroy();
    }
  }

  private static String find(Pattern pattern, String text) {
    Matcher matcher = pattern.matcher(text);
    return matcher.find() ? matcher.group(1) : null;
  }

  private static String firstLine(File file) throws IOException {
    String text = new String(Files.readAllBytes(file.toPath()), StandardCharsets.UTF_8).trim();
    int end = text.indexOf('\n');
    return end < 0 ? text : text.substring(0, end);
  }

  /** Serves the viewer and the last map under https://smac.invalid/ and refuses every other URL. */
  private final class LocalOrigin extends WebViewClient {
    @Override
    public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
      Uri url = request.getUrl();
      if (!"https".equals(url.getScheme()) || !HOST.equals(url.getHost())) {
        return response(403, "Forbidden", "text/plain", new byte[0]);
      }
      String path = String.valueOf(url.getPath());
      if (path.equals("/map.csv")) {
        byte[] csv = mapCsv;
        return csv == null
            ? response(404, "Not Found", "text/plain", new byte[0])
            : response(200, "OK", "text/csv", csv);
      }
      String mime =
          path.equals("/index.html")
              ? "text/html"
              : path.equals("/grid.js") ? "text/javascript" : null;
      if (mime == null) {
        return response(404, "Not Found", "text/plain", new byte[0]);
      }
      try (InputStream in = getAssets().open("viewer" + path)) {
        ByteArrayOutputStream body = new ByteArrayOutputStream();
        byte[] buffer = new byte[1 << 14];
        for (int count; (count = in.read(buffer)) > 0; ) {
          body.write(buffer, 0, count);
        }
        return response(200, "OK", mime, body.toByteArray());
      } catch (IOException e) {
        return response(500, "Internal Server Error", "text/plain", new byte[0]);
      }
    }

    @Override
    public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
      return true;
    }

    private WebResourceResponse response(int code, String reason, String mime, byte[] body) {
      return new WebResourceResponse(
          mime,
          "utf-8",
          code,
          reason,
          Collections.singletonMap("Cache-Control", "no-store"),
          new ByteArrayInputStream(body));
    }
  }
}
