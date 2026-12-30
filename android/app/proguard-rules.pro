# The code scanner makes these by name. Its own rule keeps the classes, but since Android's build tools 9 not how they are made,
# and then the app closes as soon as the scanner opens.
-keep class * implements com.google.firebase.components.ComponentRegistrar { <init>(); }
