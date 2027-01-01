import QtQuick 2.0
import calamares.slideshow 1.0
Presentation {
    id: slides
    Timer { interval: 11000; repeat: true; running: true; onTriggered: slides.goToNextSlide() }
    Slide {
        Rectangle {
            anchors.fill: parent; color: "#060606"
            Image { source: "slide1.png"; anchors.fill: parent; fillMode: Image.PreserveAspectCrop }
            Column {
                anchors.left: parent.left; anchors.leftMargin: 26; anchors.verticalCenter: parent.verticalCenter; spacing: 12
                Text { text: "nu_ OS"; color: "white"; font.family: "nu_ Mono"; font.pixelSize: 42; font.bold: true }
                Text { text: "Your Linux desktop"; color: "#dedede"; font.family: "nu_ Mono"; font.pixelSize: 17 }
            }
        }
    }
    Slide {
        Rectangle {
            anchors.fill: parent; color: "#101010"
            Column {
                anchors.centerIn: parent; spacing: 15
                Text { text: "From symbols to code"; color: "white"; font.family: "nu_ Mono"; font.pixelSize: 26; font.bold: true }
                Text { text: "Studio includes 84 symbols and aliases."; color: "#dddddd"; font.family: "nu_ Mono"; font.pixelSize: 16 }
                Text { text: "Press Ctrl + Enter to run a program."; color: "#dddddd"; font.family: "nu_ Mono"; font.pixelSize: 16 }
            }
        }
    }
    Slide {
        Rectangle {
            anchors.fill: parent; color: "#101010"
            Column {
                anchors.centerIn: parent; spacing: 15
                Text { text: "Keep your system current"; color: "white"; font.family: "nu_ Mono"; font.pixelSize: 25; font.bold: true }
                Text { text: "After installation, connect to the internet"; color: "#dddddd"; font.family: "nu_ Mono"; font.pixelSize: 16 }
                Text { text: "and open System → Updates."; color: "#dddddd"; font.family: "nu_ Mono"; font.pixelSize: 16 }
            }
        }
    }
}
