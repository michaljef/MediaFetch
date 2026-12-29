package cz.atrixx.michaljef.mediafetch

import org.junit.Assert.*
import org.junit.Test

class CommandsTest {
    private fun List<String>.after(name: String) = this[indexOf(name) + 1]

    @Test fun video() {
        val a = Commands.download(Options(height = 1080, from = "0:10"), "/w", null)
        assertEquals("res:1080,fps,vcodec:h264,acodec:aac", a.after("-S"))
        assertEquals("*0:10-inf", a.after("--download-sections"))
        assertTrue("--no-playlist" in a && "--embed-thumbnail" in a && "--cookies" !in a)
    }

    @Test fun audioAndPlaylist() {
        val a = Commands.download(Options(mode = "audio", audio = "mp3", playlist = true, items = "1-3, 7"), "/w", "/c")
        assertEquals("mp3", a.after("--audio-format"))
        assertEquals("1-3,7", a.after("-I"))
        assertEquals("/c", a.after("--cookies"))
    }

    @Test fun ownMetadataSurvivesSpecialCharacters() {
        val a = Commands.download(Options(meta = mapOf("title" to "A: B", "artist" to "AC\\DC 100%", "album" to " ", "evil" to "x")), "/w", null)
        assertEquals("%(id)s:%(meta_artist)s", a.after("--parse-metadata"))
        assertTrue("AC\\\\DC 100%" in a && "A: B" in a && "x" !in a && "meta_album" !in a)
    }

    @Test fun interruptedConversionStartsAgain() {
        val names = listOf("01 - a [1].mp3", "02 - b [2].webm", "02 - b [2].mp3", "02 - b [2].jpg", "03 - c [3].webm.part")
        assertEquals(listOf("02 - b [2].mp3"), Commands.unfinished(names, Options(mode = "audio", audio = "mp3")))
        assertEquals(emptyList<String>(), Commands.unfinished(listOf("a.f299.mp4", "a.f140.m4a", "a.mp4", "a.jpg"), Options(container = "mp4")))
    }

    @Test fun convert() {
        val a = Commands.convert("i", "o.mp3", "mp3", mapOf("title" to "T"), true, "", "5")
        assertEquals(listOf("i", "5", "title=T", "o.mp3"), listOf(a.after("-i"), a.after("-to"), a.after("-metadata"), a.last()))
    }

    @Test fun texts() {
        assertEquals("1-3,7", Commands.ranges(listOf(3, 1, 2, 7)))
        assertEquals("https://a.b/c?d=1", Commands.link("Koukni https://a.b/c?d=1 dobrý"))
        assertNull(Commands.link("lofi"))
        assertTrue(Commands.youtube("https://m.youtube.com/watch?v=1") && Commands.youtube("https://youtu.be/1") && !Commands.youtube("https://notyoutube.com/1"))
    }
}
