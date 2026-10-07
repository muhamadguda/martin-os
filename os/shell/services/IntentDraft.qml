pragma Singleton
import QtQuick
import Quickshell

// Unsent thoughts survive realm navigation, without being written to disk or sent.
Singleton {
    property string text: ""
}
