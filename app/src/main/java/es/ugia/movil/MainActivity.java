package es.ugia.movil;

import android.app.Activity;
import android.content.Intent;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.OpenableColumns;
import android.view.Gravity;
import android.widget.*;
import android.graphics.Color;

public class MainActivity extends Activity {
    private static final int PICK_MODEL = 7;
    private TextView status;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setGravity(Gravity.CENTER_HORIZONTAL);
        int p = (int)(24 * getResources().getDisplayMetrics().density);
        layout.setPadding(p,p*2,p,p);
        layout.setBackgroundColor(Color.rgb(17,19,24));
        ImageView logo = new ImageView(this);
        logo.setImageResource(es.ugia.movil.R.drawable.ugia_logo);
        logo.setContentDescription("Logotipo UGIA Móvil");
        layout.addView(logo, new LinearLayout.LayoutParams(p*5,p*5));
        TextView title = new TextView(this);
        title.setText("UGIA Móvil");
        title.setTextSize(27);
        title.setTextColor(Color.WHITE);
        layout.addView(title);
        status = new TextView(this);
        status.setTextColor(Color.LTGRAY);
        status.setPadding(0,p,0,p);
        layout.addView(status);
        Button pick = new Button(this);
        pick.setText("Seleccionar modelo GGUF");
        pick.setOnClickListener(v -> {
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            i.setType("application/octet-stream");
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
            startActivityForResult(i,PICK_MODEL);
        });
        layout.addView(pick);
        TextView note = new TextView(this);
        note.setText("Prototipo local. Motor de inferencia pendiente de integración. No se realizan consultas en la nube.");
        note.setTextColor(Color.LTGRAY);
        note.setPadding(0,p,0,0);
        layout.addView(note);
        setContentView(layout);
        refresh();
    }

    private void refresh() {
        String name = getSharedPreferences("local", Context.MODE_PRIVATE).getString("modelName","");
        status.setText(name.isEmpty() ? "Ningún modelo seleccionado" : "Modelo seleccionado: " + name + "\nNo cargado: motor pendiente.");
    }

    @Override protected void onActivityResult(int requestCode,int resultCode,Intent data) {
        super.onActivityResult(requestCode,resultCode,data);
        if(requestCode != PICK_MODEL || resultCode != RESULT_OK || data == null || data.getData() == null) return;
        Uri uri=data.getData();
        String name="";
        try(Cursor c=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME},null,null,null)) {
            if(c!=null && c.moveToFirst()) name=c.getString(0);
        } catch(Exception e) { Toast.makeText(this,"No se pudo leer el archivo",Toast.LENGTH_SHORT).show(); return; }
        if(name==null || !name.toLowerCase(java.util.Locale.ROOT).endsWith(".gguf")) {
            Toast.makeText(this,"Selecciona un archivo .gguf",Toast.LENGTH_SHORT).show(); return;
        }
        try {
            getContentResolver().takePersistableUriPermission(uri,Intent.FLAG_GRANT_READ_URI_PERMISSION);
            getSharedPreferences("local",MODE_PRIVATE).edit().putString("modelUri",uri.toString()).putString("modelName",name).apply();
            refresh();
        } catch(SecurityException e) { Toast.makeText(this,"No se puede conservar el permiso de lectura",Toast.LENGTH_SHORT).show(); }
    }
}
